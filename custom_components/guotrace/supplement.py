"""Optional, per-Pinduoduo-account logistics lookup using a paired Cainiao session."""

from __future__ import annotations

import asyncio
from dataclasses import replace
import logging
import re
from time import monotonic
from typing import TYPE_CHECKING

from .api import ROUTE_FIELDS, CainiaoAuthError, CainiaoError, CainiaoRateLimitError, CainiaoVerificationRequired
from .const import (
    CONF_CAINIAO_ENTRY,
    DATA_COORDINATORS,
    DOMAIN,
    PLATFORM_CAINIAO,
    PLATFORM_PDD,
    PLATFORM_TAOBAO,
)
from .models import (
    COMPLETED_STATUSES, Parcel, ParcelSnapshot, ParcelStatus, _parse_event_time,
    newest_event, normalize_status, ticket_from_scan, confirms_station_completion,
)
from .visibility import DATA_VISIBILITY, shipment_key

if TYPE_CHECKING:
    from .coordinator import GuoTraceCoordinator

_LOGGER = logging.getLogger(__name__)


def station_arrival(parcel, events, *, paired=True):
    """Promote active PDD shipments only on a current, explicit pickup milestone."""
    if parcel.source != PLATFORM_PDD or parcel.canonical_status not in (
        ParcelStatus.IN_TRANSIT, ParcelStatus.OUT_FOR_DELIVERY, ParcelStatus.UNKNOWN,
        ParcelStatus.READY_FOR_PICKUP, ParcelStatus.PENDING_SHIPMENT,
    ):
        return None
    latest = newest_event(events)
    if not latest:
        return None
    status = normalize_status("", latest.text)
    if status in COMPLETED_STATUSES:
        # A generic station signature does not prove collection by a recipient.
        if paired and parcel.canonical_status != ParcelStatus.READY_FOR_PICKUP:
            return None
        if status == ParcelStatus.DELIVERED and not confirms_station_completion(latest.text) and not any(word in latest.text for word in (
            "本人已签收", "本人签收", "收件人已签收", "收件人签收",
            "签收人：本人", "签收人：【本人】", "已交付收件人",
        )):
            return None
        if not _parse_event_time(latest.time):
            return None
    elif status != ParcelStatus.READY_FOR_PICKUP:
        return None
    if any(term in latest.text for term in ("尚未", "还未", "未入库", "请勿前往", "等待入库")):
        return None
    before = _parse_event_time(parcel.latest_time)
    after = _parse_event_time(latest.time)
    if before and (not after or after < before):
        return None
    # A relay must not transfer another account's pickup code, title or address.
    if status in COMPLETED_STATUSES:
        return replace(
            parcel, canonical_status=status, latest_event=latest.text, latest_time=latest.time,
            signed_time=latest.time, pickup_code="", timeline=list(events),
            timeline_source="cainiao" if paired else "",
        )
    code = parcel.pickup_code
    if not paired and not code and not parcel.pickup_withheld:
        code = ticket_from_scan(latest.text, parcel.tracking_number)
    return replace(
        parcel, canonical_status=ParcelStatus.READY_FOR_PICKUP, pickup_code=code,
        latest_event=latest.text, latest_time=latest.time or parcel.latest_time,
        timeline=list(events), timeline_source="cainiao" if paired else "",
    )


class PddSupplement:
    """Use only server-side waybills from the owner. Never try another account."""

    def __init__(self, owner: GuoTraceCoordinator) -> None:
        self.owner = owner
        self.entry_id = (
            owner.entry.options.get(CONF_CAINIAO_ENTRY) if owner.platform == PLATFORM_PDD else None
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
        if parcel.source != PLATFORM_PDD or len(parcel.timeline) >= 2:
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

    def status(self) -> str:
        """Describe this pairing without disclosing the selected account."""
        if not self.entry_id or self.entry_id == "off":
            return "off"
        source = self._paired()
        if source is None:
            return "unavailable"
        return "paused" if source.extra_pause or source._supplement_after > monotonic() else "ready"

    async def lookup(self, parcel: Parcel) -> dict:
        """Caller holds the PDD lock. Only acquire a separate Cainiao lock in this direction."""
        source = self._paired()
        if not source or not self._eligible(parcel):
            return {}
        cached = self._cached(parcel)
        if cached is not None:
            return cached
        if source.extra_pause or source._supplement_after > monotonic():
            return {}
        try:
            async with asyncio.timeout(12), source._provider_lock:
                if (
                    self._paired() is not source
                    or not self._eligible(parcel)
                    or source.extra_pause
                    or source._supplement_after > monotonic()
                ):
                    return {}
                detail = await source.client.async_shipping_detail(parcel.tracking_number)
                if self._paired() is not source or not self._eligible(parcel):
                    return {}
                source._save_credentials()
        except (CainiaoVerificationRequired, CainiaoRateLimitError) as err:
            source.note_request_result(
                "supplement", "verify" if isinstance(err, CainiaoVerificationRequired) else "limited"
            )
            return {}
        except CainiaoAuthError:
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
        """Backfill a bounded selection and honor current station scans on active parcels."""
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
            for key in ROUTE_FIELDS:
                if detail.get(key) and not getattr(parcel, key):
                    setattr(parcel, key, detail[key])
                    changed = True
            events = detail.get("timeline") or []
            # Don't attach stale station instructions, even to the details view.
            if events and parcel.latest_time:
                stamp = _parse_event_time(newest_event(events).time)
                known = _parse_event_time(parcel.latest_time)
                if known and stamp and stamp < known:
                    continue
            if updated := station_arrival(parcel, events):
                parcel.canonical_status = updated.canonical_status
                parcel.signed_time, parcel.pickup_code = updated.signed_time, updated.pickup_code
                parcel.latest_event, parcel.latest_time = updated.latest_event, updated.latest_time
                parcel.timeline, parcel.timeline_source = updated.timeline, updated.timeline_source
                changed = True
                continue
            if len(events) <= len(parcel.timeline):
                continue
            parcel.timeline = list(events)
            parcel.timeline_source = "cainiao"
            latest = newest_event(events)
            if latest and parcel.latest_event in {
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
