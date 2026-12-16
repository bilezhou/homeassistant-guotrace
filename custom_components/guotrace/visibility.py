"""Local display preferences shared by GuoTrace dashboards."""

from __future__ import annotations

import asyncio
import re
from hashlib import sha256

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DATA_COORDINATORS, DOMAIN
from .models import Parcel

DATA_VISIBILITY = "visibility"
DATA_HIDDEN_LINKS = "hidden_shipment_links"
EVENT_VISIBILITY = f"{DOMAIN}_visibility_changed"


def shipment_key(parcel: Parcel) -> str:
    """Use the same waybill identity as the combined list, across accounts."""
    tracking = re.sub(r"[^A-Z0-9]", "", parcel.tracking_number.upper())
    return sha256((tracking or parcel.parcel_id).encode()).hexdigest()


def hidden_orders(coordinators, hidden: frozenset[str]) -> dict[str, str]:
    """Carry a hidden purchase over to all visible copies of its new waybill."""
    if not hidden:
        return {}
    return {
        shipment_key(parcel): parcel.order_key
        for coordinator in coordinators.values()
        if coordinator.data
        for parcel in coordinator.data.parcels
        if parcel.order_key in hidden
    }


def sync_hidden_links(hass: HomeAssistant, *, explicit: bool = False) -> frozenset[str]:
    """Notify existing sensors when another account gains or loses a hidden waybill."""
    domain = hass.data[DOMAIN]
    visibility = domain.get(DATA_VISIBILITY)
    hidden = visibility.hidden if visibility else frozenset()
    linked = frozenset(hidden_orders(domain.get(DATA_COORDINATORS, {}), hidden))
    previous = domain.get(DATA_HIDDEN_LINKS, frozenset())
    domain[DATA_HIDDEN_LINKS] = linked
    if explicit or previous != linked:
        hass.bus.async_fire(EVENT_VISIBILITY)
    return linked


class Visibility:
    """Persist only digests, with no names, addresses, waybills or account data."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = Store(hass, 1, f"{DOMAIN}.hidden", private=True)
        self._lock = asyncio.Lock()
        self.hidden: frozenset[str] = frozenset()

    async def async_load(self) -> None:
        data = await self._store.async_load()
        if data is not None:
            self.hidden = frozenset(data["hidden"])

    async def async_change(self, keys: set[str], hide: bool) -> int:
        """Publish an updated set only after the write succeeds."""
        async with self._lock:
            updated = self.hidden | keys if hide else self.hidden - keys
            count = len(updated ^ self.hidden)
            if count:
                await self._store.async_save({"hidden": sorted(updated)})
                self.hidden = updated
            return count
