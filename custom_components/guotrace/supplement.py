"""Optional, account-specific logistics lookup using a paired Cainiao session."""

from __future__ import annotations

import asyncio
import logging
import re
from time import monotonic
from typing import TYPE_CHECKING

from .api import CainiaoAuthError, CainiaoError, CainiaoRateLimitError, CainiaoVerificationRequired
from .const import (
    CONF_CAINIAO_ENTRY,
    DATA_COORDINATORS,
    DOMAIN,
    PLATFORM_CAINIAO,
    PLATFORM_PDD,
    PLATFORM_DOUYIN,
    PLATFORM_TAOBAO,
)
from .models import COMPLETED_STATUSES, Parcel, ParcelSnapshot, ParcelStatus, newest_event, normalize_status
from .visibility import DATA_VISIBILITY, shipment_key

if TYPE_CHECKING:
    from .coordinator import GuoTraceCoordinator

_LOGGER = logging.getLogger(__name__)


class PddSupplement:
    """Use only server-side waybills from the owner. Never try another account."""

    def __init__(self, owner: GuoTraceCoordinator) -> None:
        self.owner = owner
        self.entry_id = (
            owner.entry.options.get(CONF_CAINIAO_ENTRY) if owner.platform in (PLATFORM_PDD, PLATFORM_DOUYIN) else None
        )
        self.cache: dict[str, tuple[float, dict]] = {}
        self._source = None
        self._cursor = 0

    def clear(self) -> None:
        self.cache.clear()
        self._source = None

    def _paired(self):
        if not self.entry_id or self.entry_id == "off" or self.owner._unloaded:
            return None
        source = self.owner.hass.data.get(DOMAIN, {}).get(DATA_COORDINATORS, {}).get(self.entry_id)
        if source is not self._source:
            self.cache.clear()
            self._source = source
        if (
            source is None
            or source is self.owner
            or source._unloaded
            or source.platform not in (PLATFORM_CAINIAO, PLATFORM_TAOBAO)
            or not source.last_update_success
        ):
            return None
        return source

    def _eligible(self, parcel: Parcel) -> bool:
        if parcel.source not in (PLATFORM_PDD, PLATFORM_DOUYIN) or len(parcel.timeline) >= 2:
            return False
        number = parcel.tracking_number
        if not re.fullmatch(r"[A-Za-z0-9-]{8,48}", number) or not any(c.isdigit() for c in number):
            return False
        visibility = self.owner.hass.data[DOMAIN].get(DATA_VISIBILITY)
        return not visibility or shipment_key(parcel) not in visibility.hidden

    def _cached(self, parcel: Parcel) -> dict | None:
        cached = self.cache.get(parcel.parcel_id)
        if cached and cached[0] > monotonic():
            return cached[1]
        return None

    async def lookup(self, parcel: Parcel) -> dict:
        """Caller holds the PDD lock. Only acquire a separate Cainiao lock in this direction."""
        source = self._paired()
        if not source or not self._eligible(parcel):
            return {}
        cached = self._cached(parcel)
        if cached is not None:
            return cached
        if source._supplement_after > monotonic():
            return {}
        try:
            async with asyncio.timeout(12), source._provider_lock:
                if (
                    self._paired() is not source
                    or not self._eligible(parcel)
                    or source._supplement_after > monotonic()
                ):
                    return {}
                detail = await source.client.async_shipping_detail(parcel.tracking_number)
                if self._paired() is not source or not self._eligible(parcel):
                    return {}
                source._save_credentials()
        except (CainiaoAuthError, CainiaoVerificationRequired, CainiaoRateLimitError):
            # Authentication belongs to the paired account, never to PDD.
            source._supplement_after = monotonic() + 900
            return {}
        except (CainiaoError, TimeoutError):
            source._supplement_after = monotonic() + 60
            return {}
        except Exception as exc:
            _LOGGER.debug("Optional Cainiao lookup failed (%s)", type(exc).__name__)
            source._supplement_after = monotonic() + 60
            return {}
        ttl = (
            86400
            if parcel.canonical_status in COMPLETED_STATUSES and detail.get("timeline")
            else 780
        )
        self.cache[parcel.parcel_id] = (monotonic() + ttl, detail)
        return detail

    async def enrich(self, snapshot: ParcelSnapshot, limit: int) -> bool:
        """Backfill a bounded rotating selection, without replacing the marketplace state."""
        if not self._paired():
            return False
        live = {p.parcel_id for p in snapshot.parcels}
        self.cache = {k: v for k, v in self.cache.items() if k in live}
        candidates = [p for p in snapshot.parcels if self._eligible(p)]
        todo = [p for p in candidates if self._cached(p) is None]
        if todo and limit > 0:
            start = self._cursor % len(todo)
            rotated = todo[start:] + todo[:start]
            rotated.sort(key=lambda p: p.canonical_status in COMPLETED_STATUSES)
            for parcel in rotated[: min(2, limit)]:
                await self.lookup(parcel)
                self._cursor += 1
        if not self._paired():
            return False
        changed = False
        for parcel in candidates:
            detail = self._cached(parcel)
            if not detail or not self._eligible(parcel):
                continue
            if not parcel.carrier and detail.get("carrier"):
                parcel.carrier = detail["carrier"]
                parcel.carrier_code = detail.get("carrier_code") or ""
                changed = True
            events = detail.get("timeline") or []
            if len(events) <= len(parcel.timeline):
                continue
            parcel.timeline = list(events)
            parcel.timeline_source = "cainiao"
            latest = newest_event(events)
            if latest and parcel.source == PLATFORM_DOUYIN:
                parcel.latest_event = latest.text or parcel.latest_event
                parcel.latest_time = latest.time or parcel.latest_time
                parcel.latest_location = latest.location or parcel.latest_location
                inferred = normalize_status(latest.status_code, latest.text)
                if (inferred != ParcelStatus.UNKNOWN and parcel.canonical_status not in COMPLETED_STATUSES
                        and (parcel.canonical_status != ParcelStatus.READY_FOR_PICKUP
                             or inferred in COMPLETED_STATUSES)):
                    parcel.canonical_status = inferred
                    if inferred in COMPLETED_STATUSES:
                        parcel.pickup_code = ""
                        parcel.pickup_station = ""
                        parcel.signed_time = latest.time
            elif latest and parcel.latest_event in {
                "",
                "待评价",
                "已评价",
                "已完成",
                "待收货",
                "交易成功",
                "已发货",
                "已收货",
            }:
                parcel.latest_event = latest.text or parcel.latest_event
                parcel.latest_time = latest.time or parcel.latest_time
            changed = True
        return changed
