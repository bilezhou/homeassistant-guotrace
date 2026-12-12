"""Fresh-snapshot update coordinator for GuoTrace."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from math import ceil
from time import monotonic

from aiohttp import DummyCookieJar
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    CainiaoAuthError,
    CainiaoConnectionError,
    CainiaoError,
    CainiaoRateLimitError,
    CainiaoVerificationRequired,
)
from .const import (
    CONF_ACCOUNT_NAME,
    CONF_DETAIL_LIMIT,
    CONF_PLATFORM,
    DEFAULT_DETAIL_LIMIT,
    DEFAULT_PLATFORM,
    EVENT_UPDATED,
    NAME,
    PLATFORM_CAINIAO,
    PLATFORM_TAOBAO,
    PLATFORM_XIAOMI,
    UPDATE_INTERVAL,
)
from .models import ParcelSnapshot
from .providers import ParcelProvider, create_provider_client

_LOGGER = logging.getLogger(__name__)


class GuoTraceCoordinator(DataUpdateCoordinator[ParcelSnapshot]):
    """Fetch one account as a replacement snapshot on every update."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{NAME} · {entry.title}",
            update_interval=UPDATE_INTERVAL,
            always_update=True,
        )
        self.entry = entry
        self.platform = str(entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM))
        # The provider owns its own cookie state. An HA-wide jar may still hold
        # a previous account's values even after its config entry was removed.
        if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO, PLATFORM_XIAOMI):
            session = async_create_clientsession(
                hass, cookie_jar=DummyCookieJar(), auto_cleanup=False
            )
            entry.async_on_unload(session.detach)
        else:
            session = async_get_clientsession(hass)
        self.client: ParcelProvider = create_provider_client(
            session, self.platform, dict(entry.data)
        )
        self._revision = 0
        self._manual_lock = asyncio.Lock()
        self._next_manual = 0.0
        entry.async_on_unload(self.async_add_listener(self._emit_update_event))

    async def async_refresh_from_card(self) -> int:
        """Run a real refresh once per account per minute, across all clients."""
        async with self._manual_lock:
            remaining = self._next_manual - monotonic()
            if remaining > 0:
                return ceil(remaining)
            self._next_manual = monotonic() + 60
            await self.async_refresh()
            return 0

    @property
    def account_name(self) -> str:
        return (
            str(
                self.entry.options.get(
                    CONF_ACCOUNT_NAME,
                    self.entry.data.get(CONF_ACCOUNT_NAME, self.entry.title),
                )
            ).strip()
            or self.entry.title
        )

    def _emit_update_event(self) -> None:
        if self.data is None or not self.last_update_success:
            return
        self.hass.bus.async_fire(
            EVENT_UPDATED,
            {
                "entry_id": self.entry.entry_id,
                "account_id": self.data.account_id,
                "revision": self.data.revision,
            },
        )

    async def _async_update_data(self) -> ParcelSnapshot:
        try:
            snapshot = await self.client.async_fetch_snapshot(
                self.account_name,
                detail_limit=int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT)),
            )
        except (CainiaoVerificationRequired, CainiaoAuthError) as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CainiaoRateLimitError as err:
            raise UpdateFailed(str(err)) from err
        except (CainiaoConnectionError, CainiaoError) as err:
            raise UpdateFailed(str(err)) from err

        credential_updates = {
            key: value
            for key, value in self.client.credential_updates.items()
            if value is not None and value != self.entry.data.get(key)
        }
        if credential_updates:
            self.hass.config_entries.async_update_entry(
                self.entry,
                data={**self.entry.data, **credential_updates},
            )
        self._revision += 1
        notice = snapshot.coverage_notice(self.data)
        warning = " ".join(filter(None, (snapshot.warning, notice)))
        return replace(snapshot, revision=self._revision, warning=warning)
