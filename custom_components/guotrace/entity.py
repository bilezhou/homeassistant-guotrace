"""Base entity for GuoTrace."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, PROVIDERS
from .coordinator import GuoTraceCoordinator


class GuoTraceEntity(CoordinatorEntity[GuoTraceCoordinator]):
    """Entity attached to one isolated parcel account."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: GuoTraceCoordinator) -> None:
        super().__init__(coordinator)
        provider = PROVIDERS.get(coordinator.platform, {})
        provider_name = provider.get("name", coordinator.platform)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.client.account_id)},
            name=coordinator.account_name,
            manufacturer="GuoTrace Community",
            model=f"{provider_name} parcel account",
            configuration_url=provider.get("configuration_url"),
        )
