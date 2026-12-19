"""Fresh-snapshot update coordinator for GuoTrace."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from dataclasses import replace
from datetime import datetime, timezone
from inspect import signature
from math import ceil
from threading import Event
from time import monotonic

from aiohttp import DummyCookieJar
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    CainiaoAuthError,
    CainiaoConnectionError,
    CainiaoError,
    CainiaoRateLimitError,
    CainiaoResponseError,
    CainiaoSessionExpired,
    CainiaoTokenError,
    CainiaoVerificationRequired,
    parse_cookie_header,
)
from .changes import ParcelChanges
from .const import (
    CONF_ACCOUNT_NAME,
    CONF_COOKIE,
    CONF_DETAIL_LIMIT,
    CONF_PLATFORM,
    DEFAULT_DETAIL_LIMIT,
    DEFAULT_PLATFORM,
    DOMAIN,
    EVENT_PARCELS_CHANGED,
    EVENT_UPDATED,
    NAME,
    PLATFORM_CAINIAO,
    PLATFORM_JD,
    PLATFORM_PDD,
    PLATFORM_TAOBAO,
    PLATFORM_XIAOMI,
    UPDATE_INTERVAL,
)
from .follows import DATA_FOLLOWS, can_follow
from .login_history import DATA_LOGIN_HISTORY, LoginHistory, record as record_login
from .models import ParcelSnapshot, ParcelStatus
from .providers import (
    AccountMismatch,
    JdLoginRequired,
    JdPageLoginRequired,
    ParcelProvider,
    PinduoduoClient,
    create_provider_client,
    jd_profile_key,
)
from .supplement import PddSupplement, station_arrival
from .organizer import DATA_ORGANIZER
from .visibility import DATA_VISIBILITY, shipment_key, sync_hidden_links

_LOGGER = logging.getLogger(__name__)
_SUPPORTS_ENTRY = "config_entry" in signature(DataUpdateCoordinator.__init__).parameters


def _wait_seconds(seconds: float) -> int:
    """Round up, ignoring sub-microsecond noise when subtracting monotonic clocks."""
    return max(1, ceil(round(seconds, 6)))


class GuoTraceCoordinator(DataUpdateCoordinator[ParcelSnapshot]):
    """Fetch one account as a replacement snapshot on every update."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{NAME} · {entry.title}",
            update_interval=UPDATE_INTERVAL,
            always_update=True,
            **({"config_entry": entry} if _SUPPORTS_ENTRY else {}),
        )
        self.entry = entry
        self.platform = str(entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM))
        self._saved_entry_data = dict(entry.data)
        # The provider owns its own cookie state. An HA-wide jar may still hold
        # a previous account's values even after its config entry was removed.
        if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO, PLATFORM_XIAOMI, PLATFORM_PDD, PLATFORM_JD):
            session = async_create_clientsession(
                hass, cookie_jar=DummyCookieJar(), auto_cleanup=False
            )
            entry.async_on_unload(session.detach)
        else:
            session = async_get_clientsession(hass)
        self.client: ParcelProvider = create_provider_client(
            session, self.platform, dict(entry.data)
        )
        if self.platform == PLATFORM_JD and entry.options.get("jd_browser_profile") is True:
            self.client.browser_profile = jd_profile_key(entry.entry_id)
        self._revision = 0
        self._manual_lock = asyncio.Lock()
        self._provider_lock = asyncio.Lock()
        self._timeline_cache: dict[str, tuple[float, dict]] = {}
        self._next_lookup = 0.0
        self._extra_pause_until = 0.0
        self._extra_pause_reason = ""
        self._initial_pause_until = 0.0
        if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO):
            domain = getattr(hass, "data", {}).get(DOMAIN, {})
            history = domain.get(DATA_LOGIN_HISTORY)
            if isinstance(history, LoginHistory) and getattr(entry, "entry_id", None):
                reason, remaining = history.retry_window(entry.entry_id, initial=False)
                if remaining:
                    self._extra_pause_until = monotonic() + remaining
                    self._extra_pause_reason = reason
                reason, remaining = history.retry_window(entry.entry_id, initial=True)
                if remaining:
                    self._initial_pause_until = monotonic() + remaining
                    domain.setdefault("login_health", {}).setdefault(entry.entry_id, (reason, ""))
        self._unloaded = False
        self._history_stop = Event()
        self._history_task: asyncio.Task | None = None
        self._next_history = 0.0
        self._recent_snapshot: ParcelSnapshot | None = None
        self.parcel_changes = ParcelChanges()
        self._jd_valid_until = 0.0
        self._supplement_after = 0.0
        self.supplement = PddSupplement(self)
        entry.async_on_unload(self._stop_lookups)
        self.sync_log = deque(maxlen=16)
        self._next_manual = 0.0
        entry.async_on_unload(self.async_add_listener(self._emit_update_event))

    async def async_refresh_from_card(self) -> int:
        """Respect each account's manual refresh and platform backoff windows."""
        async with self._manual_lock:
            remaining = max(self._next_manual, self._extra_pause_until) - monotonic()
            if remaining > 0:
                return _wait_seconds(remaining)
            # A lookup already in flight may impose a longer wait. Release the
            # provider lock before async_refresh acquires it for the actual sync.
            if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) and self._provider_lock.locked():
                async with self._provider_lock:
                    remaining = self._extra_pause_until - monotonic()
                    if remaining > 0:
                        return _wait_seconds(remaining)
            self._next_manual = monotonic() + 60
            if isinstance(self.client, PinduoduoClient) and self.client.history_state == "complete":
                self._next_history = 0.0
            await self.async_refresh()
            return 0

    @property
    def account_name(self) -> str:
        return (
            str(
                self.entry.options.get(
                    CONF_ACCOUNT_NAME,
                    self.entry.data.get(CONF_ACCOUNT_NAME, self.entry.title),
                )
            ).strip()
            or self.entry.title
        )

    def _emit_update_event(self) -> None:
        if self._unloaded or self.data is None or not self.last_update_success:
            return
        self.hass.bus.async_fire(
            EVENT_UPDATED,
            {
                "entry_id": self.entry.entry_id,
                "account_id": self.data.account_id,
                "revision": self.data.revision,
            },
        )
        domain = self.hass.data.get(DOMAIN, {})
        visibility = domain.get(DATA_VISIBILITY)
        hidden = visibility.hidden if visibility else frozenset()
        if hidden:
            hidden = hidden.union(sync_hidden_links(self.hass))
        desk = domain.get(DATA_ORGANIZER)
        if desk and desk.collected:
            hidden = hidden.union(shipment_key(p) for p in self.data.parcels
                                  if p.canonical_status == ParcelStatus.READY_FOR_PICKUP
                                  and desk.is_collected(p))
        follows = domain.get(DATA_FOLLOWS)
        changes = self.parcel_changes.compare(
            self.data, hidden,
            followed=(lambda p: can_follow(p) and follows.enabled(self.entry.entry_id, p.parcel_id))
            if follows else None,
        )
        if changes:
            self.hass.bus.async_fire(
                EVENT_PARCELS_CHANGED, {"entry_id": self.entry.entry_id, "changes": changes}
            )

    def _stop_lookups(self) -> None:
        self._unloaded = True
        self._history_stop.set()
        if self._history_task and not self._history_task.done():
            self._history_task.cancel()
        self._timeline_cache.clear()
        self.supplement.clear()

    async def async_timeline(self, parcel_id: str) -> dict:
        """Only query shipments in this account's current snapshot."""
        async with self._provider_lock:
            if self._unloaded or self.data is None:
                return {"state": "missing"}
            parcel = next((p for p in self.data.parcels if p.parcel_id == parcel_id), None)
            if parcel is None:
                return {"state": "missing"}
            recheck_pickup = (
                self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO)
                and parcel.canonical_status == ParcelStatus.READY_FOR_PICKUP
                and self.last_update_success
            )
            read_order = (
                self.platform == PLATFORM_PDD and self.last_update_success
                and isinstance(self.client, PinduoduoClient) and self.client.can_refresh_order(parcel)
                and (len(parcel.timeline) < 2 or parcel.canonical_status == ParcelStatus.READY_FOR_PICKUP)
            )
            if len(parcel.timeline) > 1 and not (recheck_pickup or read_order):
                return {
                    "state": "ready",
                    "timeline": [e.as_dict() for e in parcel.timeline],
                    **({"timeline_source": parcel.timeline_source} if parcel.timeline_source else {}),
                }
            now = monotonic()
            cached = self._timeline_cache.get(parcel_id)
            if cached and now < cached[0]:
                return cached[1]
            if self._extra_pause_until > now:
                if self._extra_pause_reason == "verify":
                    return {"state": "verification"}
                return {"state": "busy", "retry_after": _wait_seconds(self._extra_pause_until - now)}
            if self._next_lookup > now:
                return {"state": "busy", "retry_after": _wait_seconds(self._next_lookup - now)}
            self._next_lookup = now + 1
            failed = False
            no_trace = False
            code = ""
            direct = None
            try:
                async with asyncio.timeout(18):
                    if read_order:
                        direct = await self.client.async_order_shipment(parcel)
                    if direct:
                        events = direct.timeline
                    elif read_order and len(parcel.timeline) > 1:
                        return {
                            "state": "ready", "timeline": [e.as_dict() for e in parcel.timeline],
                            "timeline_source": parcel.timeline_source,
                        }
                    elif recheck_pickup and not parcel.pickup_code:
                        events, code = await self.client.async_pickup_detail(parcel)
                    else:
                        events = await self.client.async_timeline(parcel.tracking_number)
            except CainiaoVerificationRequired:
                self.note_request_result("lookup", "verify")
                return {"state": "verification"}
            except CainiaoTokenError:
                self.note_request_result("lookup", "token_refresh")
                return {"state": "token_refresh"}
            except CainiaoAuthError as err:
                self.note_request_result("lookup", "session_expired" if isinstance(err, CainiaoSessionExpired) else "auth")
                return {"state": "authentication"}
            except CainiaoRateLimitError:
                self._next_lookup = monotonic() + 60
                self.note_request_result("lookup", "limited")
                wait = max(self._next_lookup, self._extra_pause_until) - monotonic()
                return {"state": "busy", "retry_after": _wait_seconds(wait)}
            except (CainiaoError, TimeoutError) as err:
                no_trace = isinstance(err, CainiaoResponseError)
                failed = True
                events = []
            if self._unloaded:
                return {"state": "missing"}
            if not failed:
                self._save_credentials()
            supplement = {}
            if recheck_pickup and events:
                if updated := self.client.confirmed_pickup(parcel, events):
                    parcels = [updated if p is parcel else p for p in self.data.parcels]
                    self._revision += 1
                    self.async_set_updated_data(replace(self.data, parcels=parcels, revision=self._revision))
                    if updated.canonical_status == ParcelStatus.PICKED_UP:
                        supplement["pickup_confirmed"] = True
                    else:
                        supplement["completion_status"] = updated.canonical_status.value
                        supplement["completion_time"] = updated.signed_time
            if code and not supplement and any(p is parcel for p in self.data.parcels):
                parcels = [replace(p, pickup_code=code) if p is parcel else p for p in self.data.parcels]
                self._revision += 1
                self.async_set_updated_data(replace(self.data, parcels=parcels, revision=self._revision))
                supplement["pickup_available"] = True
            if not direct and not supplement and len(events or []) < 2:
                extra = await self.supplement.lookup(parcel)
                if self._unloaded:
                    return {"state": "missing"}
                if len(extra.get("timeline") or []) > len(events or []):
                    events = extra["timeline"]
                    supplement = {"timeline_source": "cainiao", "carrier": extra.get("carrier") or ""}
                elif failed and not no_trace:
                    return {"state": "unavailable"}
            if events is None:
                return {"state": "unsupported"}
            if self.platform == PLATFORM_PDD and self.last_update_success:
                updated = direct or station_arrival(parcel, events, paired=bool(supplement))
                if direct:
                    supplement["timeline_source"] = "pdd"
                if updated and any(p is parcel for p in self.data.parcels):
                    if updated.canonical_status == ParcelStatus.PICKED_UP:
                        supplement["pickup_confirmed"] = True
                    elif updated.canonical_status == ParcelStatus.DELIVERED:
                        supplement.update(completion_status="delivered", completion_time=updated.signed_time)
                    elif updated.canonical_status == ParcelStatus.READY_FOR_PICKUP:
                        supplement["station_arrival"] = True
                        if updated.pickup_code and updated.pickup_code != parcel.pickup_code:
                            supplement["pickup_available"] = True
                    parcels = [updated if p is parcel else p for p in self.data.parcels]
                    if self._recent_snapshot is not None:
                        recent = self._recent_snapshot
                        self._recent_snapshot = replace(recent, parcels=[
                            updated if p.parcel_id == updated.parcel_id else p for p in recent.parcels
                        ])
                    self._revision += 1
                    self.async_set_updated_data(replace(self.data, parcels=parcels, revision=self._revision))
            result = {
                "state": "ready" if events else ("no_trace" if no_trace else "empty"),
                "timeline": [event.as_dict() for event in events],
                **supplement,
            }
            if self.platform == PLATFORM_PDD and not events:
                result["pdd_supplement"] = self.supplement.status()
            self._timeline_cache[parcel_id] = (monotonic() + (300 if events and not (recheck_pickup or read_order) else 30), result)
            return result

    async def async_paired_ready(self) -> None:
        """Handle startup when the selected Cainiao entry finishes loading after PDD."""
        async with self._provider_lock:
            if self._unloaded or self.data is None or not self.last_update_success:
                return
            copy = replace(self.data, parcels=[replace(p) for p in self.data.parcels])
            limit = int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT))
            if await self.supplement.enrich(copy, limit) and not self._unloaded:
                self._revision += 1
                self._timeline_cache.clear()
                self.async_set_updated_data(replace(copy, revision=self._revision))

    @property
    def extra_pause(self) -> str:
        return self._extra_pause_reason if self._extra_pause_until > monotonic() else ""

    def note_request_result(self, stage: str, result: str) -> None:
        """Share explicit platform restrictions across extra requests for this entry."""
        if self._unloaded or self.entry.data != self._saved_entry_data:
            return
        if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) and result in ("verify", "limited"):
            if self.extra_pause != "verify":
                self._extra_pause_reason = result
            self._extra_pause_until = monotonic() + UPDATE_INTERVAL.total_seconds()
        record_login(self.hass, self.entry, stage, result)

    async def _async_update_data(self) -> ParcelSnapshot:
        # Provider requests can rotate credentials. Serialize them per account.
        async with self._provider_lock:
            # A blocked attempt must not count as another provider response or
            # replace the time of the last real request, including after reload.
            if self.platform == PLATFORM_JD:
                self._check_jd_pause()
            if self._initial_pause_until > monotonic():
                raise UpdateFailed("上次读取列表未完成，暂缓重试。请等待自动同步，无需重复登录。")
            start = monotonic()
            outcome, total, tickets = "failed", None, None
            reason, stage = "", "sync"
            try:
                snapshot = await self._fetch_snapshot()
                total = len(snapshot.parcels)
                tickets = sum(bool(p.pickup_code) and not p.pickup_withheld
                              for p in snapshot.parcels if p.canonical_status == ParcelStatus.READY_FOR_PICKUP)
                outcome = "stale" if snapshot.stale else "partial" if snapshot.partial else "success"
                if snapshot.partial and getattr(self.client, "sync_issue", "") in ("limited", "token_refresh"):
                    reason = self.client.sync_issue
                if self.platform == PLATFORM_JD and self.entry.data.get("jd_paused") == "verify":
                    # A usable list can still have a challenge on the details page.
                    reason, stage = "verify", "detail"
                if self.entry.options.get("adaptive_refresh") is True:
                    idle = (outcome == "success"
                            and not any(o.get("kind") == "pending_shipment" for o in snapshot.untracked_orders)
                            and all(p.canonical_status in (ParcelStatus.PICKED_UP, ParcelStatus.DELIVERED,
                                                         ParcelStatus.CANCELLED, ParcelStatus.RETURNED)
                                    for p in snapshot.parcels))
                    self.update_interval = UPDATE_INTERVAL * (2 if idle else 1)
                return snapshot
            except ConfigEntryAuthFailed as err:
                outcome = "verify" if isinstance(err.__cause__, CainiaoVerificationRequired) else "auth"
                if isinstance(err.__cause__, CainiaoSessionExpired):
                    reason = "session_expired"
                if isinstance(err.__cause__, JdLoginRequired):
                    reason = "jd_login_required"
                if self.platform == PLATFORM_JD and isinstance(err.__cause__, AccountMismatch):
                    reason = "jd_account_mismatch"
                if isinstance(err.__cause__, JdPageLoginRequired):
                    stage = "list" if err.__cause__.reason == "hk_list_login" else "detail"
                raise
            except UpdateFailed as err:
                if isinstance(err.__cause__, CainiaoTokenError):
                    outcome = "token_refresh"
                elif isinstance(err.__cause__, CainiaoRateLimitError):
                    outcome = "limited"
                elif isinstance(err.__cause__, (CainiaoConnectionError, TimeoutError)):
                    outcome = "network"
                raise
            finally:
                checked = datetime.now(timezone.utc).isoformat()
                domain = self.hass.data.get(DOMAIN)
                if domain is not None and not self._unloaded and getattr(self.entry, "entry_id", None):
                    domain.setdefault("login_health", {})[self.entry.entry_id] = (outcome, checked)
                    if reason or outcome not in ("success", "partial", "stale"):
                        stage = getattr(self.client, "sync_stage", stage)
                    self.note_request_result(stage, reason or outcome)
                self.sync_log.appendleft({
                    "at": checked, "outcome": outcome,
                    "total": total, "tickets": tickets, "duration_ms": round(1000 * (monotonic() - start)),
                    "interval": int((getattr(self, "update_interval", None) or UPDATE_INTERVAL).total_seconds() // 60),
                })

    def _schedule_history(self, client: PinduoduoClient) -> None:
        if (not client.needs_history or self._unloaded or monotonic() < self._next_history
                or (self._history_task and not self._history_task.done())):
            return
        client.history_state = "running"
        self._history_task = self.hass.async_create_background_task(
            self._async_load_history(client), "guotrace_pdd_history"
        )

    async def _async_load_history(self, client: PinduoduoClient) -> None:
        """The initial refresh and manual refresh need only wait for the recent tabs."""
        try:
            state, pages, records, refs = await asyncio.to_thread(
                client.read_history, self.account_name, self._history_stop
            )
        except Exception:
            # Browser/response exceptions may contain private order data.
            state, pages, records, refs = "interrupted", 0, {}, {}
        async with self._provider_lock:
            if self._unloaded or self.client is not client or not client.needs_history:
                return
            client.accept_history(state, pages, records, refs)
            if state in ("login", "check", "mismatch", "redirect", "unsupported"):
                self._next_history = float("inf")
            else:
                self._next_history = monotonic() + (21600 if state == "complete" else 900)
            if self._recent_snapshot is None or not self.last_update_success:
                return
            self._revision += 1
            updated = client.with_history(self._recent_snapshot)
            await self.supplement.enrich(updated, 0)
            if self._unloaded:
                return
            # Background pagination is not a batch of newly arrived parcels.
            self.parcel_changes.compare(updated, baseline=True)
            self.async_set_updated_data(replace(updated, revision=self._revision))

    def _previous_jd(self) -> ParcelSnapshot | None:
        if self.platform != PLATFORM_JD or monotonic() >= self._jd_valid_until or not self.data:
            return None
        self._revision += 1
        return replace(
            self.data, revision=self._revision, stale=True,
            warning="京东订单页暂未加载，保留上次成功同步的记录，最长一小时。请留意更新时间。",
        )

    def _pause_jd(self, reason: str, page_reason: str | None = None) -> None:
        """Do not replay a rejected session on automatic refresh, reload or restart."""
        if self.platform != PLATFORM_JD or self._unloaded or self.entry.data != self._saved_entry_data:
            return
        manager = getattr(self.hass, "config_entries", None)
        if not getattr(manager, "async_update_entry", None):
            return
        data = dict(self.entry.data)
        if reason == "limited":
            # Local backoff, independent of the normal account polling interval.
            data["jd_retry_after"] = int(datetime.now(timezone.utc).timestamp()) + 3600
        else:
            data["jd_paused"] = reason
            data.pop("jd_pause_page", None)
            if reason == "auth" and page_reason in ("hk_list_login", "hk_detail_login"):
                data["jd_pause_page"] = page_reason
        manager.async_update_entry(self.entry, data=data)
        self._saved_entry_data = dict(self.entry.data)

    def _check_jd_pause(self) -> None:
        paused = self.entry.data.get("jd_paused")
        if paused in ("verify", "auth"):
            exc = CainiaoVerificationRequired if paused == "verify" else CainiaoAuthError
            message = "京东已暂停同步。请先在官网确认账号恢复，再在原条目重新认证。"
            raise ConfigEntryAuthFailed(message) from exc(message)
        if (self.entry.data.get("jd_retry_after") or 0) > datetime.now(timezone.utc).timestamp():
            raise UpdateFailed("京东请求过于频繁，暂缓刷新") from CainiaoRateLimitError()

    async def _fetch_snapshot(self) -> ParcelSnapshot:
        try:
            snapshot = await self.client.async_fetch_snapshot(
                self.account_name,
                detail_limit=int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT)),
            )
        except CainiaoTokenError as err:
            # A failed short-lived token rotation is not an explicit session rejection.
            # Let HA keep the ordinary refresh schedule without another request here.
            raise UpdateFailed("临时令牌更新未完成，请等待下次自动同步。") from err
        except (CainiaoVerificationRequired, CainiaoAuthError) as err:
            self._jd_valid_until = 0.0
            self._pause_jd("verify" if isinstance(err, CainiaoVerificationRequired) else "auth",
                           err.reason if isinstance(err, JdPageLoginRequired) else None)
            raise ConfigEntryAuthFailed(str(err)) from err
        except CainiaoRateLimitError as err:
            self._pause_jd("limited")
            raise UpdateFailed(str(err)) from err
        except (CainiaoConnectionError, CainiaoResponseError, TimeoutError) as err:
            if cached := self._previous_jd():
                return cached
            raise UpdateFailed(str(err)) from err
        except CainiaoError as err:
            raise UpdateFailed(str(err)) from err

        # A verified mobile login may rotate even when no waybills are readable.
        self._save_credentials()
        if self.platform == PLATFORM_JD:
            if snapshot.jd_order_state == "verification":
                self._pause_jd("verify")
            if snapshot.partial and not snapshot.parcels and not snapshot.order_summary:
                if cached := self._previous_jd():
                    if snapshot.jd_order_state in ("international_redirect", "hk_detail_redirect", "hk_no_waybill"):
                        return replace(cached, jd_order_state=snapshot.jd_order_state,
                                       warning=f"{snapshot.warning} 暂时保留上次结果，最长一小时。")
                    return cached
            else:
                self._jd_valid_until = monotonic() + 3600
        limit = int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT))
        if isinstance(self.client, PinduoduoClient):
            self._recent_snapshot = snapshot
            self._schedule_history(self.client)
            snapshot = self.client.with_history(snapshot)
        await self.supplement.enrich(snapshot, limit)
        self._timeline_cache.clear()
        self._revision += 1
        notice = snapshot.coverage_notice(self.data)
        warning = " ".join(filter(None, (snapshot.warning, notice)))
        return replace(snapshot, revision=self._revision, warning=warning)

    def _save_credentials(self) -> None:
        if self._unloaded:
            return
        if self.entry.data != self._saved_entry_data:
            # Reauthentication finished while the old coordinator was fetching.
            return
        credential_updates = {
            key: value
            for key, value in self.client.credential_updates.items()
            if value is not None and value != self.entry.data.get(key)
        }
        if credential_updates:
            saved_kind = "fields_saved"
            if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO):
                before = parse_cookie_header(self.entry.data.get(CONF_COOKIE, ""))
                after = parse_cookie_header(credential_updates.get(CONF_COOKIE, ""))
                changed = {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
                if before and not changed:
                    return
                if changed and changed <= {"_m_h5_tk", "_m_h5_tk_enc"}:
                    saved_kind = "temporary_saved"
                if "cookie2" in changed and before.get("cookie2") and after.get("cookie2"):
                    credential_updates["cainiao_last_rotation"] = datetime.now(timezone.utc).isoformat()
            if self.platform == PLATFORM_JD and CONF_COOKIE in credential_updates:
                if credential_updates.get("jd_backup_cookie") == "":
                    saved_kind = "switch"
                    credential_updates["jd_last_switch"] = datetime.now(timezone.utc).isoformat()
                    credential_updates["jd_last_rotation"] = None
                else:
                    credential_updates["jd_last_rotation"] = datetime.now(timezone.utc).isoformat()
            self.hass.config_entries.async_update_entry(
                self.entry,
                data={**self.entry.data, **credential_updates},
            )
            self._saved_entry_data = dict(self.entry.data)
            if all(self.entry.data.get(k) == v for k, v in credential_updates.items()):
                self.note_request_result("save", saved_kind)
