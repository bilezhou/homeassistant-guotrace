"""Summary sensors for automation-friendly parcel counts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_INCLUDE_OTHER_SCOPES, DOMAIN, PLATFORM_CAINIAO, PLATFORM_JD, PLATFORM_TAOBAO
from .coordinator import GuoTraceCoordinator
from .entity import GuoTraceEntity


@dataclass(frozen=True, kw_only=True)
class GuoTraceSensorDescription(SensorEntityDescription):
    """Description of a snapshot-derived sensor."""

    count_key: str | None = None


SENSORS: tuple[GuoTraceSensorDescription, ...] = (
    GuoTraceSensorDescription(key="total", translation_key="total", count_key="total", icon="mdi:package-variant"),
    GuoTraceSensorDescription(key="active", translation_key="active", count_key="active", icon="mdi:truck-fast-outline"),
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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up summary sensors for one account."""

    coordinator: GuoTraceCoordinator = entry.runtime_data
    async_add_entities(
        GuoTraceSensor(coordinator, entry, description) for description in SENSORS
    )


class GuoTraceSensor(GuoTraceEntity, SensorEntity):
    """One count or diagnostic value from the latest fresh snapshot."""

    entity_description: GuoTraceSensorDescription

    def __init__(
        self,
        coordinator: GuoTraceCoordinator,
        entry: ConfigEntry,
        description: GuoTraceSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.data.get('account_id', entry.entry_id)}_{description.key}"

    @property
    def native_value(self) -> int | datetime | None:
        data = self.coordinator.data
        if data is None:
            return None
        if self.entity_description.count_key is not None:
            if data.platform == PLATFORM_JD and data.partial and not data.parcels:
                return None
            include = self.coordinator.entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
            return data.sensor_counts(include).get(self.entity_description.count_key, 0)
        try:
            return datetime.fromisoformat(data.updated_at.replace("Z", "+00:00"))
        except ValueError:
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if data is None:
            return {}
        return {
            "integration": DOMAIN,
            "entry_id": self.coordinator.entry.entry_id,
            "guotrace_entry_id": self.coordinator.entry.entry_id,
            "account_name": data.account_name,
            "platform": data.platform,
            "revision": data.revision,
            "partial": data.partial,
            "stale": data.stale,
            "warning": data.warning,
            **({"sensor_scope": "all" if self.coordinator.entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
                else "direct"} if data.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) else {}),
            **(data.scope_summary() if self.entity_description.key == "last_update" else {}),
            **({"order_summary": data.order_summary} if data.order_summary else {}),
            **({"cainiao_supplemented": sum(p.timeline_source == "cainiao" for p in data.parcels)}
               if data.platform == "pdd" and self.entity_description.key == "last_update" else {}),
        }
