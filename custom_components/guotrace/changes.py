"""Detect per-account shipment changes without publishing shipment details."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from .models import ACTIVE_STATUSES, Parcel, ParcelSnapshot, ParcelStatus, _parse_event_time
from .visibility import shipment_key


@dataclass(frozen=True, slots=True)
class _Reading:
    status: ParcelStatus
    time: datetime | None
    fingerprint: bytes


def _milestone(parcel: Parcel) -> str:
    """Use fixed tokens only. Carrier messages may contain addresses or phone numbers."""
    if parcel.canonical_status == ParcelStatus.READY_FOR_PICKUP:
        text = parcel.pickup_station + " " + parcel.latest_event
        if any(word in text for word in ("快递柜", "自提柜", "丰巢")):
            return "locker"
        if "驿站" in text:
            return "station"
    if parcel.canonical_status == ParcelStatus.IN_TRANSIT:
        for label, words in (
            ("departed", ("已离开", "已发往", "已发出")),
            ("arrived", ("已到达", "已抵达")),
            ("collected", ("已揽收", "已收件")),
        ):
            if any(word in parcel.latest_event for word in words):
                return label
    return parcel.canonical_status.value


class ParcelChanges:
    """Retain only the latest status, event time and a digest, never raw text."""

    def __init__(self) -> None:
        self._seen: dict[str, _Reading] = {}
        self._initialized = False

    def compare(
        self, snapshot: ParcelSnapshot, hidden: frozenset[str] = frozenset(), *,
        baseline: bool = False, followed: Callable[[Parcel], bool] | None = None,
    ) -> list[dict[str, str | bool]]:
        if snapshot.stale:
            return []
        changes = {}
        for parcel in snapshot.parcels:
            if not parcel.tracking_number or parcel.account_scope not in ("", "direct"):
                continue
            key = "gt_" + parcel.parcel_id
            status = parcel.canonical_status
            text = " ".join(parcel.latest_event.split())
            location = " ".join(parcel.latest_location.split())
            event = sha256(f"{text}\0{location}".encode()).digest() if text or location else b""
            at = _parse_event_time(str(parcel.latest_time or ""))
            previous = self._seen.get(key)
            if previous and previous.time and at and at < previous.time:
                continue
            if previous and status == ParcelStatus.UNKNOWN:
                # A temporary loss of detail is not a new logistics milestone.
                continue
            kind = ""
            if previous is None:
                if status in ACTIVE_STATUSES or status == ParcelStatus.EXCEPTION:
                    kind = "new"
            elif status != previous.status:
                kind = "status"
            elif status in ACTIVE_STATUSES or status == ParcelStatus.EXCEPTION:
                if not event:
                    continue
                if event != previous.fingerprint or (at and previous.time and at > previous.time):
                    kind = "progress"
            self._seen[key] = _Reading(status, at or (previous.time if previous else None), event)
            if not kind or baseline or not self._initialized:
                continue
            if hidden and (shipment_key(parcel) in hidden or parcel.order_key in hidden):
                continue
            changes[key] = {
                "id": key, "status": status.value, "change": kind, "milestone": _milestone(parcel),
                **({"followed": followed(parcel)} if followed else {}),
            }
        # Retain missing records across partial responses and short provider outages.
        if len(self._seen) > max(5000, len(snapshot.parcels) * 2):
            current = {"gt_" + item.parcel_id for item in snapshot.parcels}
            self._seen = {k: v for k, v in self._seen.items() if k in current}
        self._initialized = True
        return list(changes.values())
