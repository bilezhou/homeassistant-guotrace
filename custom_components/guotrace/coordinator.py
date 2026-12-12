"""Fresh-snapshot update coordinator for GuoTrace."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from inspect import signature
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
    CainiaoResponseError,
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
    PLATFORM_PDD,
    PLATFORM_TAOBAO,
    PLATFORM_XIAOMI,
    UPDATE_INTERVAL,
)
from .models import ParcelSnapshot, ParcelStatus
from .supplement import PddSupplement
from .providers import ParcelProvider, create_provider_client

_LOGGER = logging.getLogger(__name__)
_SUPPORTS_ENTRY = "config_entry" in signature(DataUpdateCoordinator.__init__).parameters


class GuoTraceCoordinator(DataUpdateCoordinator[ParcelSnapshot]):
    """Fetch one account as a replacement snapshot on every update."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{NAME} · {entry.title}",
            update_interval=UPDATE_INTERVAL,
            always_update=True,
            **({"config_entry": entry} if _SUPPORTS_ENTRY else {}),
        )
        self.entry = entry
        self.platform = str(entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM))
        # The provider owns its own cookie state. An HA-wide jar may still hold
        # a previous account's values even after its config entry was removed.
        if self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO, PLATFORM_XIAOMI, PLATFORM_PDD):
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
        self._provider_lock = asyncio.Lock()
        self._timeline_cache: dict[str, tuple[float, dict]] = {}
        self._next_lookup = 0.0
        self._unloaded = False
        self._supplement_after = 0.0
        self.supplement = PddSupplement(self)
        entry.async_on_unload(self._stop_lookups)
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

    def _stop_lookups(self) -> None:
        self._unloaded = True
        self._timeline_cache.clear()
        self.supplement.clear()

    async def async_timeline(self, parcel_id: str) -> dict:
        """Only query shipments in this account's current snapshot."""
        async with self._provider_lock:
            if self._unloaded or self.data is None:
                return {"state": "missing"}
            parcel = next((p for p in self.data.parcels if p.parcel_id == parcel_id), None)
            if parcel is None:
                return {"state": "missing"}
            recheck_pickup = (
                self.platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO)
                and parcel.canonical_status == ParcelStatus.READY_FOR_PICKUP
                and self.last_update_success
            )
            if len(parcel.timeline) > 1 and not recheck_pickup:
                return {
                    "state": "ready",
                    "timeline": [e.as_dict() for e in parcel.timeline],
                    **({"timeline_source": parcel.timeline_source} if parcel.timeline_source else {}),
                }
            now = monotonic()
            cached = self._timeline_cache.get(parcel_id)
            if cached and now < cached[0]:
                return cached[1]
            if self._next_lookup > now:
                return {"state": "busy", "retry_after": ceil(self._next_lookup - now)}
            self._next_lookup = now + 1
            failed = False
            no_trace = False
            try:
                async with asyncio.timeout(18):
                    events = await self.client.async_timeline(parcel.tracking_number)
            except CainiaoVerificationRequired:
                return {"state": "verification"}
            except CainiaoAuthError:
                return {"state": "authentication"}
            except CainiaoRateLimitError:
                self._next_lookup = monotonic() + 60
                return {"state": "busy", "retry_after": 60}
            except (CainiaoError, TimeoutError) as err:
                no_trace = isinstance(err, CainiaoResponseError)
                failed = True
                events = []
            if self._unloaded:
                return {"state": "missing"}
            if not failed:
                self._save_credentials()
            supplement = {}
            if recheck_pickup and events:
                if updated := self.client.confirmed_pickup(parcel, events):
                    parcels = [updated if p is parcel else p for p in self.data.parcels]
                    self._revision += 1
                    self.async_set_updated_data(replace(self.data, parcels=parcels, revision=self._revision))
                    supplement["pickup_confirmed"] = True
            if len(events or []) < 2:
                extra = await self.supplement.lookup(parcel)
                if self._unloaded:
                    return {"state": "missing"}
                if len(extra.get("timeline") or []) > len(events or []):
                    events = extra["timeline"]
                    supplement = {"timeline_source": "cainiao", "carrier": extra.get("carrier") or ""}
                elif failed and not no_trace:
                    return {"state": "unavailable"}
            if events is None:
                return {"state": "unsupported"}
            result = {
                "state": "ready" if events else ("no_trace" if no_trace else "empty"),
                "timeline": [event.as_dict() for event in events],
                **supplement,
            }
            self._timeline_cache[parcel_id] = (monotonic() + (300 if events and not recheck_pickup else 30), result)
            return result

    async def async_paired_ready(self) -> None:
        """Handle startup when the selected Cainiao entry finishes loading after PDD."""
        async with self._provider_lock:
            if self._unloaded or self.data is None or not self.last_update_success:
                return
            copy = replace(self.data, parcels=[replace(p) for p in self.data.parcels])
            limit = int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT))
            if await self.supplement.enrich(copy, limit) and not self._unloaded:
                self._revision += 1
                self._timeline_cache.clear()
                self.async_set_updated_data(replace(copy, revision=self._revision))

    async def _async_update_data(self) -> ParcelSnapshot:
        # Provider requests can rotate credentials. Serialize them per account.
        async with self._provider_lock:
            return await self._fetch_snapshot()

    async def _fetch_snapshot(self) -> ParcelSnapshot:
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

        self._save_credentials()
        limit = int(self.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT))
        await self.supplement.enrich(snapshot, limit)
        self._timeline_cache.clear()
        self._revision += 1
        notice = snapshot.coverage_notice(self.data)
        warning = " ".join(filter(None, (snapshot.warning, notice)))
        return replace(snapshot, revision=self._revision, warning=warning)

    def _save_credentials(self) -> None:
        if self._unloaded:
            return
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
