"""Local, per-user parcel notes. Never add these to coordinator snapshots."""

from __future__ import annotations

import asyncio
import re
from hashlib import sha256

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import Parcel
from .visibility import shipment_key

DATA_NOTES = "notes"
NOTE_LIMIT = 120
NOTE_MODES = ("below", "replace")


def _key(user_id: str, parcel: Parcel) -> str:
    """Match duplicate, unmasked waybills across accounts for one HA user."""
    tracking = parcel.tracking_number or ""
    if user_id and not tracking and parcel.has_identity:
        return sha256(f"{user_id}:{shipment_key(parcel)}".encode()).hexdigest()
    if not user_id or not re.fullmatch(r"[A-Za-z0-9 -]+", tracking) or not re.search(r"\d", tracking):
        return ""
    return sha256(f"{user_id}:{shipment_key(parcel)}".encode()).hexdigest()


def _revision(key: str, note: str, replace_title: bool) -> str:
    # Preserve old revisions for normal notes. A mode-only edit must invalidate
    # other open editors, even when the note text itself did not change.
    prefix = "replace:" if replace_title else ""
    return sha256(f"{prefix}{key}:{note}".encode()).hexdigest() if note else ""


class ParcelNotes:
    """Serialize edits and reject stale writes from another open dashboard."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = Store(hass, 1, f"{DOMAIN}.notes", private=True)
        self._lock = asyncio.Lock()
        self._notes: dict[str, str] = {}
        self._titles: set[str] = set()

    async def async_load(self) -> None:
        data = await self._store.async_load()
        if data:
            self._notes = data["notes"]
            self._titles = set(data.get("titles", ())).intersection(self._notes)

    def fields(self, user_id: str, parcel: Parcel) -> dict[str, str]:
        """Only the requesting connection gets a copy of its own note."""
        if not (key := _key(user_id, parcel)):
            return {}
        note = self._notes.get(key, "")
        replace_title = key in self._titles
        return {
            "note": note,
            "note_revision": _revision(key, note, replace_title),
            "note_mode": "replace" if replace_title else "below",
        }

    async def async_set(
        self, user_id: str, parcel: Parcel, text: str, expected: str, mode: str | None = None
    ) -> dict[str, str] | None:
        key = _key(user_id, parcel)
        note = " ".join(text.split())
        if mode is not None and mode not in NOTE_MODES:
            raise ValueError("Invalid note mode")
        if not key or len(text) > NOTE_LIMIT or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", note):
            raise ValueError("Invalid parcel note")
        async with self._lock:
            current = self._notes.get(key, "")
            was_title = key in self._titles
            if _revision(key, current, was_title) != expected:
                return None
            # Older cards omit the mode. Clearing a note always restores the name.
            as_title = bool(note) and (was_title if mode is None else mode == "replace")
            if note != current or as_title != was_title:
                updated = self._notes.copy()
                titles = self._titles.copy()
                if note:
                    updated[key] = note
                else:
                    updated.pop(key, None)
                if as_title:
                    titles.add(key)
                else:
                    titles.discard(key)
                data = {"notes": updated, "titles": sorted(titles)}
                await self._store.async_save(data)
                # HA Store can log a disk error without raising it to the caller.
                if await self._store.async_load() != data:
                    raise OSError("Could not verify saved parcel notes")
                self._notes = updated
                self._titles = titles
            return self.fields(user_id, parcel)
