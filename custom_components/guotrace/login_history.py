"""Bounded, per-entry login events. Never accept provider text or credential values."""

from __future__ import annotations

from hashlib import sha256
import logging
from time import time

from .const import DOMAIN, UPDATE_INTERVAL

DATA_LOGIN_HISTORY = "login_history"
WINDOW = 7 * 24 * 60
CAP = 768
_LOGGER = logging.getLogger(__name__)
_STAGES = frozenset({"sync", "list", "page", "detail", "lookup", "supplement", "reauth", "save"})
_RESULTS = frozenset({
    "success", "partial", "stale", "token_refresh", "session_expired", "auth", "verify",
    "limited", "network", "failed", "temporary_saved", "fields_saved", "switch", "reauth_ok",
    "jd_login_required", "jd_account_mismatch",
})


def _key(entry_id: str) -> str:
    return sha256(entry_id.encode()).hexdigest()


def _valid(row, now):
    return (
        isinstance(row, (list, tuple)) and len(row) == 3
        and type(row[0]) is int and now - WINDOW < row[0] <= now
        and isinstance(row[1], str) and row[1] in _STAGES
        and isinstance(row[2], str) and row[2] in _RESULTS
    )


class LoginHistory:
    """Persist minute, stage and outcome only. All updates run on HA's event loop."""

    def __init__(self, hass):
        from homeassistant.helpers.storage import Store

        self.store = Store(hass, 1, f"{DOMAIN}.login_history", private=True)
        self.rows: dict[str, list] = {}
        self.persistent = True

    async def async_load(self):
        try:
            data = await self.store.async_load()
        except Exception:
            # Do not overwrite an unreadable history file or fail integration setup.
            self.persistent = False
            _LOGGER.warning("Login history unavailable on disk, using memory for this run")
            return
        now = int(time() // 60)
        if not isinstance(data, dict):
            return
        for key, values in data.items():
            if (isinstance(key, str) and len(key) == 64 and all(c in "0123456789abcdef" for c in key)
                    and isinstance(values, list)):
                valid = [list(row) for row in values[-CAP:] if _valid(row, now)]
                if valid:
                    self.rows[key] = sorted(valid, key=lambda row: row[0])
        if self.rows != data:
            self._save()

    def _save(self):
        if self.persistent:
            try:
                self.store.async_delay_save(lambda: {k: list(v) for k, v in self.rows.items()}, 10)
            except Exception:
                self.persistent = False
                _LOGGER.warning("Login history will remain in memory for this run")

    async def prune(self, *_):
        now = int(time() // 60)
        changed = False
        for key, values in list(self.rows.items()):
            keep = [row for row in values if _valid(row, now)]
            if len(keep) != len(values):
                changed = True
                if keep:
                    self.rows[key] = keep
                else:
                    self.rows.pop(key)
        if changed:
            self._save()

    def remove(self, entry_id):
        if self.rows.pop(_key(entry_id), None) is not None:
            self._save()

    def add(self, entry_id, stage, result):
        now = int(time() // 60)
        row = [now, stage, result]
        if not isinstance(entry_id, str) or not entry_id or not _valid(row, now):
            return
        values = self.rows.setdefault(_key(entry_id), [])
        values.append(row)
        del values[:-CAP]
        self._save()

    def retry_window(self, entry_id: str, *, initial: bool) -> tuple[str, float]:
        """Recover only the remaining delay for this account from the saved minutes."""
        now = time()
        for minute, stage, result in reversed(self.rows.get(_key(entry_id), ())):
            # A saved minute has no seconds. Use its end so restart cannot
            # shorten a restriction. Never move the deadline to restart time.
            if minute * 60 > now:
                continue
            remaining = (minute + 1) * 60 + UPDATE_INTERVAL.total_seconds() - now
            if remaining <= 0 or result == "reauth_ok":
                break
            if initial:
                # Only a failed first page can block setup. A challenge in
                # a supplementary request must not block the normal list.
                if stage in ("supplement", "lookup", "save"):
                    continue
                if stage != "list" or result not in ("token_refresh", "limited"):
                    break
            elif result not in ("verify", "limited"):
                continue
            return result, remaining
        return "", 0.0

    def summary(self, entry_id):
        """Keep the latest transitions and the totals, without exact timestamps."""
        now = int(time() // 60)
        records = [r for r in self.rows.get(_key(entry_id), ()) if _valid(r, now)]
        if not records:
            return {}
        totals = {}
        events = []
        last = {}
        latest = records[-1][0]
        recovered, pending, configured = 0, None, None
        evidence = {}
        for minute, stage, outcome in records:
            if outcome == "reauth_ok":
                configured = minute
            if outcome == "session_expired" and configured is not None:
                evidence["expiry_after_config"] = minute - configured
                configured = None
            if outcome == "jd_login_required" and configured is not None:
                evidence["jd_login_after_config"] = minute - configured
                configured = None
            if outcome in {"switch", "jd_account_mismatch"}:
                configured = None
            if outcome in {"reauth_ok", "session_expired", "verify", "auth", "switch",
                           "jd_login_required", "jd_account_mismatch"}:
                pending = None
            elif outcome == "token_refresh" and stage != "lookup" and pending is None:
                pending = minute
            elif outcome == "success" and pending is not None:
                recovered += 1
                evidence["last_recovery"] = minute - pending
                pending = None
        for minute, stage, outcome in reversed(records):
            totals[outcome] = totals.get(outcome, 0) + 1
            last.setdefault(outcome, latest - minute)
            if events and (stage, outcome) == (events[-1]["stage"], events[-1]["outcome"]):
                events[-1]["count"] += 1
            else:
                events.append({"ago": latest - minute, "stage": stage, "outcome": outcome, "count": 1})
        return {"minutes": latest - records[0][0], "totals": totals, "last": last, "events": events[:24],
                "recovered": recovered, **evidence, "persistent": self.persistent}


def record(hass, entry, stage, result):
    history = getattr(hass, "data", {}).get(DOMAIN, {}).get(DATA_LOGIN_HISTORY)
    if history is not None:
        history.add(getattr(entry, "entry_id", None), stage, result)
