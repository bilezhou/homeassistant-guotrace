"""Privacy-preserving diagnostics for GuoTrace."""

from __future__ import annotations

from urllib.parse import urlsplit

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT
from .coordinator import GuoTraceCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    """Return structure and counts without cookies, codes, addresses, or traces."""

    coordinator: GuoTraceCoordinator = entry.runtime_data
    snapshot = coordinator.data
    packages = []
    if snapshot is not None:
        for parcel in snapshot.parcels:
            image_host = ""
            if parcel.image_url:
                try:
                    image_host = urlsplit(parcel.image_url).hostname or ""
                except ValueError:
                    image_host = "invalid"
            packages.append(
                {
                    "source": parcel.source,
                    "carrier": parcel.carrier,
                    "canonical_status": parcel.canonical_status.value,
                    "has_pickup_code": bool(parcel.pickup_code),
                    "has_image": bool(parcel.image_url),
                    "image_host": image_host,
                    "timeline_event_count": len(parcel.timeline),
                    "has_eta": bool(parcel.estimated_delivery),
                }
            )
    return {
        "entry": {
            "version": entry.version,
            "platform": coordinator.platform,
            "detail_limit": entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT),
        },
        "snapshot": {
            "updated_at": snapshot.updated_at if snapshot else None,
            "revision": snapshot.revision if snapshot else None,
            "partial": snapshot.partial if snapshot else None,
            "warning": snapshot.warning if snapshot else None,
            "counts": snapshot.counts if snapshot else {},
            "packages": packages,
        },
    }
