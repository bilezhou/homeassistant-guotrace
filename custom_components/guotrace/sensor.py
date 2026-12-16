"""Account-scoped parcel counts and optional, live-only automation details."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_EXCLUDE_HIDDEN, CONF_INCLUDE_OTHER_SCOPES, CONF_PARCEL_ATTRIBUTES,
    DATA_COORDINATORS, DATA_COURIER, DOMAIN,
    PLATFORM_CAINIAO, PLATFORM_JD, PLATFORM_TAOBAO,
)
from .coordinator import GuoTraceCoordinator
from .entity import GuoTraceEntity
from .models import Parcel, ParcelSnapshot, ParcelStatus, mask_tracking_number, status_groups
from .organizer import DATA_ORGANIZER, projected
from .visibility import DATA_HIDDEN_LINKS, DATA_VISIBILITY, EVENT_VISIBILITY, hidden_orders, shipment_key


@dataclass(frozen=True, kw_only=True)
class GuoTraceSensorDescription(SensorEntityDescription):
    """Description of a snapshot-derived sensor."""

    count_key: str | None = None


SENSORS: tuple[GuoTraceSensorDescription, ...] = (
    GuoTraceSensorDescription(key="total", translation_key="total", count_key="total", icon="mdi:package-variant"),
    GuoTraceSensorDescription(key="active", translation_key="active", count_key="active", icon="mdi:truck-fast-outline"),
    GuoTraceSensorDescription(
        key="pending_shipment", translation_key="pending_shipment",
        count_key="pending_shipment", icon="mdi:package-variant-closed",
    ),
    GuoTraceSensorDescription(key="in_transit", translation_key="in_transit", count_key="in_transit", icon="mdi:truck-delivery-outline"),
    GuoTraceSensorDescription(key="out_for_delivery", translation_key="out_for_delivery", count_key="out_for_delivery", icon="mdi:truck-check-outline"),
    GuoTraceSensorDescription(key="ready_for_pickup", translation_key="ready_for_pickup", count_key="ready_for_pickup", icon="mdi:package-variant-closed-check"),
    GuoTraceSensorDescription(key="completed", translation_key="completed", count_key="completed", icon="mdi:package-check"),
    GuoTraceSensorDescription(key="exception", translation_key="exception", count_key="exception", icon="mdi:package-variant-closed-remove"),
    GuoTraceSensorDescription(key="unknown", translation_key="unknown", count_key="unknown", icon="mdi:help-box-outline", entity_category=EntityCategory.DIAGNOSTIC),
    GuoTraceSensorDescription(
        key="last_update",
        translation_key="last_update",
        device_class=SensorDeviceClass.TIMESTAMP,
        icon="mdi:update",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


def _image(value: str) -> str:
    """Expose a product image without user info, signed query or fragment."""
    try:
        url = urlsplit(value)
        if url.scheme == "https" and url.hostname and url.username is None:
            return url._replace(query="", fragment="").geturl()
    except ValueError:
        pass
    return ""


def _parcel_detail(parcel: Parcel, mode: str) -> dict[str, Any]:
    if mode == "full":
        # Serialize the normalized model, never client/session objects or personal notes.
        row = parcel.as_dict(include_sensitive=True)
        row["image_url"] = _image(parcel.image_url)
        if parcel.pickup_withheld or parcel.canonical_status != ParcelStatus.READY_FOR_PICKUP:
            row["pickup_code"] = ""
        row.setdefault("account_scope", "direct")
        row.setdefault("order_time", "")
        row.setdefault("timeline_source", "")
        return row
    # No free-form events or locations here. Even a single scan may contain a phone number.
    return {
        "parcel_id": parcel.parcel_id,
        "source": parcel.source,
        "account_scope": parcel.account_scope or "direct",
        "carrier": parcel.carrier,
        "masked_tracking_number": mask_tracking_number(parcel.tracking_number),
        "canonical_status": parcel.canonical_status.value,
        "latest_time": parcel.latest_time,
        "signed_time": parcel.signed_time,
        "order_time": parcel.order_time,
    }


class _AccountDetails:
    """Build each row once per account snapshot and share it among matching sensors."""

    def __init__(self, coordinator: GuoTraceCoordinator) -> None:
        self.coordinator = coordinator
        self.snapshot: ParcelSnapshot | None = None
        self.signature: tuple = ()
        self.groups: dict[str, list[dict[str, Any]]] = {}
        self._source = self._marks = self._projection = None
        self.visible_counts: dict[str, int] = {}
        self.hidden_counts: dict[str, int] = {}
        self.orders: list[dict[str, str]] = []

    def current(self):
        source = self.coordinator.data
        desk = self.coordinator.hass.data.get(DOMAIN, {}).get(DATA_ORGANIZER)
        if source is None or not desk or not desk.collected:
            return source
        if self._source is not source or self._marks is not desk.collected:
            self._source, self._marks = source, desk.collected
            self._projection = projected(source, desk)
        return self._projection

    def _ensure_index(self, data: ParcelSnapshot) -> None:
        options = self.coordinator.entry.options
        mode = options.get(CONF_PARCEL_ATTRIBUTES, "counts")
        if mode not in ("masked", "full"):
            mode = "counts"
        domain = self.coordinator.hass.data.get(DOMAIN, {})
        visibility = domain.get(DATA_VISIBILITY)
        hidden = visibility.hidden if visibility else frozenset()
        include = options.get(CONF_INCLUDE_OTHER_SCOPES) is True
        signature = (data.revision, mode, include, hidden, domain.get(DATA_HIDDEN_LINKS))
        if data is not self.snapshot or signature != self.signature:
            linked = hidden_orders(domain.get(DATA_COORDINATORS, {}), hidden)
            self._index(data, mode, include, hidden, set(linked))
            self.snapshot, self.signature = data, signature

    def visible_count(self, data: ParcelSnapshot, key: str) -> int:
        self._ensure_index(data)
        return self.visible_counts.get(key, 0)

    def attributes(self, data: ParcelSnapshot, key: str) -> dict[str, Any]:
        options = self.coordinator.entry.options
        mode = options.get(CONF_PARCEL_ATTRIBUTES, "counts")
        if mode not in ("masked", "full"):
            return {"parcel_attributes": "counts"}
        self._ensure_index(data)
        rows = self.groups.get(key, [])
        result = {
            "parcel_attributes": mode,
            "parcel_schema": 1,
            "parcels": rows,
            "parcel_count": len(rows),
            "hidden_count": self.hidden_counts.get(key, 0),
        }
        if key in ("total", "pending_shipment"):
            orders = self.orders if key == "total" else [
                order for order in self.orders if order["kind"] == "pending_shipment"
            ]
            result.update(untracked_orders=orders, untracked_count=len(orders))
        return result

    def _index(
        self, data: ParcelSnapshot, mode: str, include: bool,
        hidden: frozenset[str], linked: set[str],
    ) -> None:
        self.groups, self.hidden_counts, self.orders = {}, {}, []
        self.visible_counts = {}
        courier = self.coordinator.hass.data.get(DOMAIN, {}).get(DATA_COURIER)
        hidden_shipments = hidden.union(linked)
        shipped = {p.order_key for p in data.parcels if p.order_key}
        for parcel in data.parcels:
            if not data.in_sensor_scope(parcel.account_scope, include):
                continue
            groups = status_groups(parcel.canonical_status)
            if hidden and (parcel.order_key in hidden or shipment_key(parcel) in hidden_shipments):
                for group in groups:
                    self.hidden_counts[group] = self.hidden_counts.get(group, 0) + 1
                continue
            for group in groups:
                self.visible_counts[group] = self.visible_counts.get(group, 0) + 1
            if mode == "counts":
                continue
            row = _parcel_detail(parcel, mode)
            # Reuse the same cached fallback as the card. Reading a sensor never runs a query.
            if mode == "full" and not row["timeline"] and courier and courier.service != "off":
                extra = courier.cached(parcel)
                if extra and extra.get("timeline"):
                    row["timeline"] = extra["timeline"]
                    row["timeline_source"] = extra["timeline_source"]
                    row["carrier"] = row["carrier"] or extra["carrier"]
            for group in groups:
                self.groups.setdefault(group, []).append(row)
        if mode == "counts":
            return
        for order in data.untracked_orders:
            order_key = order.get("order_key")
            if order_key and (order_key in hidden or order_key in shipped):
                continue
            scope = order.get("account_scope") or "direct"
            if not data.in_sensor_scope(scope, include):
                continue
            if order_key:
                shipped.add(order_key)
            info = {
                "kind": order.get("kind", "order"),
                "date": order.get("date", ""),
                "source": order.get("source", data.platform),
                "account_scope": scope,
            }
            if mode == "full":
                info.update(
                    title=order.get("title", ""), status=order.get("status", ""),
                    image_url=_image(order.get("image_url", "")),
                )
            self.orders.append(info)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up summary sensors for one account."""

    coordinator: GuoTraceCoordinator = entry.runtime_data
    details = _AccountDetails(coordinator)
    entities = [GuoTraceSensor(coordinator, entry, description, details) for description in SENSORS]
    async_add_entities(entities)

    @callback
    def visibility_changed(_event) -> None:
        # Update state immediately, without requesting a new provider sync or alert.
        details.snapshot = None
        for entity in entities:
            if entity.hass is not None and entity.entity_description.count_key:
                entity.async_write_ha_state()

    entry.async_on_unload(hass.bus.async_listen(EVENT_VISIBILITY, visibility_changed))


class GuoTraceSensor(GuoTraceEntity, SensorEntity):
    """One count or diagnostic value from the latest fresh snapshot."""

    entity_description: GuoTraceSensorDescription
    _unrecorded_attributes = frozenset({"parcels", "untracked_orders"})

    def __init__(
        self,
        coordinator: GuoTraceCoordinator,
        entry: ConfigEntry,
        description: GuoTraceSensorDescription,
        details: _AccountDetails | None = None,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._details = details or _AccountDetails(coordinator)
        self._attr_unique_id = f"{entry.data.get('account_id', entry.entry_id)}_{description.key}"

    @property
    def native_value(self) -> int | datetime | None:
        data = self._details.current()
        if data is None:
            return None
        if self.entity_description.count_key is not None:
            if data.platform == PLATFORM_JD and data.partial and not data.parcels:
                return None
            if self.coordinator.entry.options.get(CONF_EXCLUDE_HIDDEN) is True:
                return self._details.visible_count(data, self.entity_description.count_key)
            include = self.coordinator.entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
            return data.sensor_counts(include).get(self.entity_description.count_key, 0)
        try:
            return datetime.fromisoformat(data.updated_at.replace("Z", "+00:00"))
        except ValueError:
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self._details.current()
        if data is None:
            return {}
        return {
            "integration": DOMAIN,
            **(self._details.attributes(data, self.entity_description.count_key)
               if self.entity_description.count_key else {}),
            "entry_id": self.coordinator.entry.entry_id,
            "guotrace_entry_id": self.coordinator.entry.entry_id,
            "account_name": data.account_name,
            "platform": data.platform,
            "revision": data.revision,
            "partial": data.partial,
            "stale": data.stale,
            **({"exclude_hidden": True} if self.entity_description.count_key
               and self.coordinator.entry.options.get(CONF_EXCLUDE_HIDDEN) is True else {}),
            "warning": data.warning,
            **({"jd_order_state": "stale" if data.stale else data.jd_order_state or "unknown",
                "jd_read_source": data.jd_read_source or "unknown"}
               if data.platform == PLATFORM_JD and self.entity_description.key == "last_update" else {}),
            **({"sensor_scope": "all" if self.coordinator.entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
                else "direct"} if data.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) else {}),
            **(data.scope_summary() if self.entity_description.key == "last_update" else {}),
            **({"order_summary": data.order_summary} if data.order_summary else {}),
            **({"cainiao_supplemented": sum(p.timeline_source == "cainiao" for p in data.parcels)}
               if data.platform == "pdd" and self.entity_description.key == "last_update" else {}),
        }
