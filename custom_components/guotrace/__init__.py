"""裹迹 · GuoTrace Home Assistant integration.

This project is a GPL-3.0-only derivative of O96u/ParcelHelper. It is not an
official Cainiao, Taobao, or Home Assistant integration.
"""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_PLATFORM,
    DATA_COORDINATORS,
    DATA_COURIER,
    DATA_FRONTEND_REGISTERED,
    DATA_WEBSOCKET_REGISTERED,
    DEFAULT_PLATFORM,
    DOMAIN,
    PLATFORM_DOUYIN,
    PLATFORMS,
    UPDATE_INTERVAL,
)
from .coordinator import GuoTraceCoordinator
from .courier import CourierFallback
from .follows import DATA_FOLLOWS, ParcelFollows
from .frontend import async_register_frontend
from .notes import DATA_NOTES, ParcelNotes
from .visibility import DATA_VISIBILITY, Visibility
from .websocket import async_register_websocket


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register process-wide frontend and WebSocket facilities."""

    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data.setdefault(DATA_COORDINATORS, {})
    if DATA_FOLLOWS not in domain_data:
        follows = ParcelFollows(hass)
        await follows.async_load()
        domain_data[DATA_FOLLOWS] = follows
    if DATA_VISIBILITY not in domain_data:
        visibility = Visibility(hass)
        await visibility.async_load()
        domain_data[DATA_VISIBILITY] = visibility
    if DATA_NOTES not in domain_data:
        notes = ParcelNotes(hass)
        await notes.async_load()
        domain_data[DATA_NOTES] = notes
    if DATA_COURIER not in domain_data:
        from homeassistant.helpers.event import async_track_time_interval

        courier = CourierFallback(hass)
        courier.settings = await courier.store.async_load() or {}
        domain_data[DATA_COURIER] = courier
        async_track_time_interval(hass, courier.poll, UPDATE_INTERVAL)
    if not domain_data.get(DATA_WEBSOCKET_REGISTERED):
        async_register_websocket(hass)
        domain_data[DATA_WEBSOCKET_REGISTERED] = True
    if not domain_data.get(DATA_FRONTEND_REGISTERED):
        await async_register_frontend(hass)
        domain_data[DATA_FRONTEND_REGISTERED] = True
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one isolated parcel account."""

    coordinator = GuoTraceCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    coordinator.parcel_changes.compare(coordinator.data, baseline=True)
    entry.runtime_data = coordinator
    if coordinator.platform == PLATFORM_DOUYIN and entry.data.get("douyin_entity"):
        from .douyin import register_receiver

        register_receiver(hass, coordinator)
    hass.data.setdefault(DOMAIN, {}).setdefault(DATA_COORDINATORS, {})[entry.entry_id] = coordinator
    if not hasattr(config_entries, "OptionsFlowWithReload"):
        # Older HA passes both token renewals and settings changes to this listener.
        original_options = dict(entry.options)

        async def reload_options(hass: HomeAssistant, updated: ConfigEntry) -> None:
            if updated.options != original_options:
                await hass.config_entries.async_reload(updated.entry_id)

        entry.async_on_unload(entry.add_update_listener(reload_options))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    for other in hass.data[DOMAIN][DATA_COORDINATORS].values():
        if other.supplement.entry_id == entry.entry_id:
            hass.async_create_task(other.async_paired_ready())
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Add the provider key to accounts created by the Cainiao-only release."""

    if entry.version < 2:
        hass.config_entries.async_update_entry(
            entry,
            data={CONF_PLATFORM: DEFAULT_PLATFORM, **entry.data},
            version=2,
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an account and remove it from rich-data queries."""

    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).get(DATA_COORDINATORS, {}).pop(entry.entry_id, None)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Forget the private inbox when its account is removed."""
    if entry.data.get(CONF_PLATFORM) == PLATFORM_DOUYIN:
        from .douyin import inbox_store

        await inbox_store(hass, entry.entry_id).async_remove()
