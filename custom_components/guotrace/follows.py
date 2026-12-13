"""Household automation preferences, scoped to an HA entry and opaque parcel ID."""

from __future__ import annotations

import asyncio
import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import Parcel

DATA_FOLLOWS = "follows"
EVENT_FOLLOWS = f"{DOMAIN}_follows_changed"


def can_follow(parcel: Parcel) -> bool:
    """Only follow direct, identifiable shipments that can emit changes."""
    number = parcel.tracking_number or ""
    if not number and parcel.has_identity:
        return parcel.account_scope in ("", "direct")
    return bool(
        parcel.account_scope in ("", "direct")
        and re.fullmatch(r"[A-Za-z0-9 -]+", number)
        and re.search(r"\d", number)
    )


class ParcelFollows:
    """Persist explicit choices separately from each account's default."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = Store(hass, 1, f"{DOMAIN}.follows", private=True)
        self._lock = asyncio.Lock()
        self._rules: dict[str, dict[str, bool]] = {}

    async def async_load(self) -> None:
        self._rules = await self._store.async_load() or {}

    def enabled(self, entry_id: str, parcel_id: str = "") -> bool:
        rules = self._rules.get(entry_id, {})
        return rules.get(parcel_id, rules.get("all", False))

    def fields(self, entry_id: str, parcel_id: str) -> dict:
        return {
            "parcel_id": parcel_id,
            "followed": self.enabled(entry_id, parcel_id),
            "override": parcel_id in self._rules.get(entry_id, {}),
        }

    async def async_change(
        self, entry_id: str, parcel_id: str, value: bool | None
    ) -> bool:
        """None restores the account default. Repeated requests are idempotent."""
        async with self._lock:
            updated = self._rules.copy()
            rules = updated.get(entry_id, {}).copy()
            key = parcel_id or "all"
            if value is None or (not parcel_id and not value):
                rules.pop(key, None)
            else:
                rules[key] = value
            if rules:
                updated[entry_id] = rules
            else:
                updated.pop(entry_id, None)
            if updated == self._rules:
                return False
            await self._store.async_save(updated)
            if await self._store.async_load() != updated:
                raise OSError("Could not verify follow settings")
            self._rules = updated
            return True
