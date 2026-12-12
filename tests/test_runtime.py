"""Exercise HA entry lifecycle and WebSocket boundaries with synthetic data."""

import json
import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def runtime(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "custom_components" / "guotrace"
    package = ModuleType("guotrace_runtime_test")
    package.__path__ = [str(root)]
    package.__package__ = package.__name__
    api = SimpleNamespace(websocket_command=lambda _: lambda fn: fn, async_response=lambda fn: fn)
    entries = SimpleNamespace(ConfigEntry=object, OptionsFlowWithReload=object)
    sessions = MagicMock()

    class Coordinator:
        def __class_getitem__(cls, _):
            return cls

        def __init__(self, hass, *args, **kwargs):
            self.hass = hass
            self.data = None
            self.last_update_success = True
            self.remove_listener = MagicMock()

        def async_add_listener(self, listener):
            self.listener = listener
            return self.remove_listener

        async def async_config_entry_first_refresh(self):
            self.data = await self._async_update_data()

    deps = {
        package.__name__: package,
        f"{package.__name__}.frontend": MagicMock(),
        "voluptuous": MagicMock(),
        "homeassistant": SimpleNamespace(config_entries=entries),
        "homeassistant.config_entries": entries,
        "homeassistant.components": SimpleNamespace(websocket_api=api),
        "homeassistant.core": SimpleNamespace(HomeAssistant=object),
        "homeassistant.exceptions": SimpleNamespace(ConfigEntryAuthFailed=PermissionError),
        "homeassistant.helpers.aiohttp_client": sessions,
        "homeassistant.helpers.update_coordinator": SimpleNamespace(
            DataUpdateCoordinator=Coordinator, UpdateFailed=RuntimeError
        ),
    }
    for key, value in deps.items():
        monkeypatch.setitem(sys.modules, key, value)
    try:
        init = root / "__init__.py"
        exec(compile(init.read_bytes(), str(init), "exec"), vars(package))
        package.diagnostics = import_module(f"{package.__name__}.diagnostics")
        package.sessions = sessions
        yield package
    finally:
        for name in list(sys.modules):
            if name.startswith(f"{package.__name__}."):
                del sys.modules[name]


def snapshot(runtime, account, status="in_transit"):
    models = runtime.models
    parcel = models.Parcel(
        account,
        "private name",
        "private-12345",
        title="private product",
        carrier="private carrier",
        image_url="https://private.example/item",
        canonical_status=models.ParcelStatus(status),
        pickup_code="private code",
    )
    return models.ParcelSnapshot(
        account,
        "private name",
        [parcel],
        "private time",
        warning="private message",
        untracked_orders=[{"title": "private order"}],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("modern", [False, True])
@pytest.mark.parametrize("platform", ["cainiao", "jd"])
async def test_renewal_does_not_reload_or_leak_listeners(runtime, monkeypatch, modern, platform):
    if not modern:
        del runtime.config_entries.OptionsFlowWithReload
    unload, listeners = [], []
    entry = SimpleNamespace(
        entry_id="id",
        title="test",
        data={"platform": platform, "cookie": "old"},
        options={},
        async_on_unload=unload.append,
    )

    def listen(callback):
        listeners.append(callback)
        return lambda: listeners.remove(callback)

    def update(entry, data):
        entry.data = data

    entry.add_update_listener = listen
    config = SimpleNamespace(
        async_forward_entry_setups=AsyncMock(),
        async_reload=AsyncMock(),
        async_update_entry=MagicMock(side_effect=update),
        async_unload_platforms=AsyncMock(return_value=True),
    )
    hass = SimpleNamespace(config_entries=config, data={}, bus=MagicMock())
    client = SimpleNamespace(
        async_fetch_snapshot=AsyncMock(return_value=snapshot(runtime, "one")),
        credential_updates={"cookie": "renewed"},
    )
    monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: client)
    assert await runtime.async_setup_entry(hass, entry)
    coord = entry.runtime_data
    client.credential_updates = {"cookie": "next"}
    coord.data = await coord._async_update_data()
    assert entry.data["cookie"] == "next"
    assert len(listeners) == (0 if modern else 1)
    for listener in listeners:
        await listener(hass, entry)
    config.async_reload.assert_not_awaited()
    if not modern:
        entry.options = {"detail_limit": 9}
        await listeners[0](hass, entry)
        config.async_reload.assert_awaited_once_with("id")
    coord.last_update_success = False
    coord.listener()
    hass.bus.async_fire.assert_not_called()
    assert await runtime.async_unload_entry(hass, entry)
    for remove in unload:
        remove()
    assert not listeners
    coord.remove_listener.assert_called_once()
    runtime.sessions.async_get_clientsession.return_value.detach.assert_not_called()
    assert runtime.sessions.async_create_clientsession.return_value.detach.call_count == (
        platform == "cainiao"
    )


@pytest.mark.asyncio
async def test_diagnostics_never_return_provider_text(runtime):
    report = runtime.diagnostics.async_get_config_entry_diagnostics
    entry = SimpleNamespace(
        data={"platform": "private", "cookie": "private"},
        options={"detail_limit": "private"},
        version=2,
    )
    result = await report(None, entry)
    assert result["snapshot"] is None and "private" not in json.dumps(result)
    error = RuntimeError("private traceback")
    error.__cause__ = runtime.api.CainiaoRateLimitError("private provider error")
    entry.runtime_data = SimpleNamespace(
        data=snapshot(runtime, "private"), last_update_success=False, last_exception=error
    )
    result = await report(None, entry)
    assert "private" not in json.dumps(result)
    assert result["sync"] == {"success": False, "error": "rate_limit"}
    assert result["snapshot"]["with_image"] == result["snapshot"]["with_pickup_code"] == 1
    assert result["snapshot"]["counts"]["in_transit"] == 1


@pytest.mark.asyncio
async def test_summary_only_deduplicates_and_respects_entry_scope(runtime, monkeypatch):
    accounts = {
        key: SimpleNamespace(
            data=snapshot(runtime, key, status),
            last_update_success=True,
            async_refresh_from_card=AsyncMock(return_value=40),
        )
        for key, status in (("private1", "in_transit"), ("private2", "delivered"))
    }
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    connection = MagicMock()

    async def request(**kwargs):
        await runtime.websocket.websocket_packages(hass, connection, {"id": 1, **kwargs})
        return connection.send_result.call_args.args[1]

    full = await request()
    monkeypatch.setattr(
        runtime.models.Parcel,
        "as_dict",
        MagicMock(side_effect=AssertionError("unexpected details")),
    )
    data = await request(summary_only=True)
    assert "private" not in json.dumps(data)
    assert data["counts"] == full["counts"]
    assert data["counts"]["total"] == data["counts"]["completed"] == 1
    assert data["account_count"] == data["attention"] == 2
    data = await request(summary_only=True, entry_ids=["private1"], refresh=True)
    assert data["counts"]["in_transit"] == 1 and data["retry_after"] == 40
    accounts["private2"].async_refresh_from_card.assert_not_awaited()
    data = await request(summary_only=True, entry_ids=["missing"])
    assert data["account_count"] == 0 and data["attention"] == 1


@pytest.mark.asyncio
async def test_refresh_scope_independent_cooldowns_and_failure(runtime):
    accounts = {
        key: SimpleNamespace(
            data=snapshot(runtime, key),
            last_update_success=True,
            async_refresh_from_card=AsyncMock(return_value=0),
        )
        for key in ("a", "b", "outside")
    }
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    conn = MagicMock()
    msg = {"id": 1, "entry_ids": ["a", "b"], "refresh": True}
    await runtime.websocket.websocket_packages(hass, conn, {**msg, "refresh_entry_id": "a"})
    accounts["a"].async_refresh_from_card.assert_awaited_once()
    accounts["b"].async_refresh_from_card.assert_not_awaited()
    accounts["a"].async_refresh_from_card.return_value = 23
    await runtime.websocket.websocket_packages(hass, conn, msg)
    rows = conn.send_result.call_args.args[1]["accounts"]
    assert [(row["entry_id"], row["retry_after"]) for row in rows] == [("a", 23), ("b", 0)]
    accounts["b"].async_refresh_from_card.assert_awaited_once()
    accounts["b"].async_refresh_from_card.side_effect = RuntimeError("test error")
    await runtime.websocket.websocket_packages(hass, conn, msg)
    rows = conn.send_result.call_args.args[1]["accounts"]
    assert not rows[0]["stale"] and rows[1]["stale"]
    accounts["outside"].async_refresh_from_card.assert_not_awaited()
