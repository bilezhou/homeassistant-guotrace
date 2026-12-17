"""Private pickup notes and reversible household collection corrections."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import re
from uuid import uuid4

from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import ParcelStatus, _parse_event_time
from .visibility import shipment_key

DATA_ORGANIZER = "organizer"


def _clean(value: str, size: int) -> str:
    if not isinstance(value, str) or len(value) > size or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", value):
        raise ValueError
    return value.strip()


def _owner(user_id: str) -> str:
    if not user_id:
        raise ValueError
    return sha256(user_id.encode()).hexdigest()


def _current(data, now):
    stamp = _parse_event_time(data or "")
    return bool(stamp and stamp > now - timedelta(days=90))


def projected(snapshot, organizer):
    """Keep the provider snapshot intact, including the original timeline and signature."""
    marks = organizer.collected if organizer else {}
    if not marks or snapshot is None:
        return snapshot
    parcels = []
    now = datetime.now(timezone.utc)
    for p in snapshot.parcels:
        if p.canonical_status == ParcelStatus.READY_FOR_PICKUP and (
                marked := marks.get(shipment_key(p))) and _current(marked, now):
            p = replace(p, canonical_status=ParcelStatus.PICKED_UP, pickup_code="",
                        manual_collection_at=marked)
        parcels.append(p)
    return replace(snapshot, parcels=parcels)


class Organizer:
    """Do not export private entries to sensors, logs or other users."""

    def __init__(self, hass):
        self._store = Store(hass, 1, f"{DOMAIN}.organizer", private=True)
        self._lock = asyncio.Lock()
        self.people = {}
        self.collected = {}

    async def async_load(self):
        data = await self._store.async_load() or {}
        self.people = data.get("people", {})
        self.collected = data.get("collected", {})

    async def _commit(self, people, collected):
        now = datetime.now(timezone.utc)
        data = {
            "people": {k: {**v, "items": [x for x in v["items"] if _current(x["updated"], now)]}
                       for k, v in people.items()},
            "collected": {k: v for k, v in collected.items() if _current(v, now)},
        }
        await self._store.async_save(data)
        if await self._store.async_load() != data:
            raise OSError("Pickup preferences could not be verified")
        self.people, self.collected = data["people"], data["collected"]

    def personal(self, user_id):
        state = self.people.get(_owner(user_id), {})
        now = datetime.now(timezone.utc)
        return {"revision": state.get("revision", ""), "aliases": list(state.get("aliases", [])),
                "items": [dict(x) for x in state.get("items", []) if _current(x["updated"], now)]}

    async def async_change(self, user_id, msg):
        async with self._lock:
            state = self.personal(user_id)
            if state["revision"] != msg.get("revision", ""):
                return None
            rows, aliases = state["items"], state["aliases"]
            action, item = msg["action"], msg.get("key", "")
            now = datetime.now(timezone.utc).isoformat()
            if action == "alias":
                word, label = _clean(msg.get("keyword", ""), 36), _clean(msg.get("label", ""), 30)
                if not word or not label:
                    raise ValueError
                aliases = [{"keyword": word, "label": label}] + [a for a in aliases if a["keyword"] != word]
                if len(aliases) > 50:
                    raise ValueError
            elif action == "unalias":
                aliases = [a for a in aliases if a["keyword"] != item]
            elif action == "save":
                code = _clean(msg.get("ticket", ""), 24).replace("－", "-")
                label = _clean(msg.get("label", ""), 48)
                station = _clean(msg.get("station", ""), 60)
                number = _clean(msg.get("tracking", ""), 48).upper()
                if number and not re.fullmatch(r"(?:[0-9]{8,40}|(?=[A-Z0-9-]*[0-9])[A-Z][A-Z0-9-]{7,47})", number):
                    raise ValueError
                plain = code.replace("-", "")
                if not code and not number:
                    raise ValueError
                if code and (not re.fullmatch(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+){0,3}", code)
                             or not 3 <= len(plain) <= 12 or not re.search("[0-9]", code)
                             or (plain.isdigit() and len(plain) > 8) or plain.upper() == number.replace("-", "")):
                    raise ValueError
                if (item and not any(x["key"] == item for x in rows)) or (not item and len(rows) >= 100):
                    raise ValueError
                if any(x["key"] != item and not x["done"] and (
                    (number and x["tracking"] == number)
                    or (not number and not x["tracking"] and (x["ticket"], x["station"]) == (code, station))
                ) for x in rows):
                    raise ValueError
                rows = [{"key": item or uuid4().hex, "ticket": code, "station": station,
                         "tracking": number, "label": label, "updated": now, "done": False},
                        *(x for x in rows if x["key"] != item)]
            elif action in ("delete", "done", "undo"):
                row = next((x for x in rows if x["key"] == item), None)
                if not row:
                    raise ValueError
                if action == "delete":
                    rows.remove(row)
                else:
                    row.update(done=action == "done", updated=now)
            else:
                raise ValueError
            record = {"revision": uuid4().hex, "aliases": aliases, "items": rows}
            await self._commit({**self.people, _owner(user_id): record}, self.collected)
            return self.personal(user_id)

    def is_collected(self, parcel):
        return _current(self.collected.get(shipment_key(parcel)), datetime.now(timezone.utc))

    async def async_collect(self, parcel, undo, expected):
        key = shipment_key(parcel)
        async with self._lock:
            old = self.collected.get(key, "")
            if not _current(old, datetime.now(timezone.utc)):
                old = ""
            if old != expected or bool(old) != undo:
                return False
            marks = dict(self.collected)
            if undo:
                marks.pop(key, None)
            else:
                marks[key] = datetime.now(timezone.utc).isoformat()
            await self._commit(self.people, marks)
            return True
