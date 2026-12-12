"""Exercise Xiaomi flow state with synthetic responses and a minimal HA adapter."""

import asyncio
from importlib import import_module
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiohttp import DummyCookieJar
import pytest


@pytest.fixture
def flow_module(qr_login, monkeypatch):
    class Flow:
        def __init_subclass__(cls, **kwargs):
            super().__init_subclass__()

        def async_show_form(self, **kwargs):
            return kwargs

        def async_remove(self):
            pass

    shared = object()
    deps = {
        "voluptuous": MagicMock(),
        "homeassistant": SimpleNamespace(config_entries=SimpleNamespace(
            ConfigFlow=Flow, OptionsFlow=object,
        )),
        "homeassistant.core": SimpleNamespace(callback=lambda fn: fn),
        "homeassistant.data_entry_flow": SimpleNamespace(AbortFlow=type("AbortFlow", (Exception,), {})),
        "homeassistant.helpers.selector": MagicMock(),
        "homeassistant.helpers.aiohttp_client": SimpleNamespace(
            async_create_clientsession=lambda hass, **kw: SimpleNamespace(**kw, detach=MagicMock()),
            async_get_clientsession=lambda hass: shared,
        ),
    }
    for name, stub in deps.items():
        monkeypatch.setitem(sys.modules, name, stub)
    name = f"{qr_login.__package__}.config_flow"
    try:
        yield import_module(name)
    finally:
        sys.modules.pop(name, None)


def test_xiaomi_flows_are_isolated_from_each_other_and_the_shared_session(flow_module):
    async def run():
        first, second = flow_module.GuoTraceConfigFlow(), flow_module.GuoTraceConfigFlow()
        first.hass = second.hass = object()
        session = first._provider_session("xiaomi")
        assert session is not second._provider_session("xiaomi")
        assert session is first._provider_session("xiaomi")
        assert isinstance(session.cookie_jar, DummyCookieJar)
        first.async_remove()
        session.detach.assert_called_once()
        second.async_remove()

    asyncio.run(run())


@pytest.mark.parametrize("confirmed", [False, True])
def test_xiaomi_failed_confirmation_does_not_reuse_the_old_code(flow_module, confirmed, monkeypatch):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = "xiaomi"
        flow._qr_state = flow_module.QrState("sample", "NEW")
        login = flow_module.XiaomiQrLogin(flow._provider_session("xiaomi"))
        flow._qr_login = login
        if confirmed:
            login._credentials = {"service_token": "sample", "user_id": "demo"}
            flow._async_create_provider_entry = AsyncMock(side_effect=flow_module.XiaomiSessionRejected())
            expected = "xiaomi_session_rejected"
        else:
            login.async_check = AsyncMock(side_effect=flow_module.CainiaoAuthError())
            expected = "xiaomi_service_failed"
        result = await flow.async_step_xiaomi_qr({})
        assert result["errors"] == {"base": expected}
        assert flow._qr_state is None and flow._qr_login is None
        assert not login._credentials
        new_code = flow_module.QrState("fresh", "NEW")
        monkeypatch.setattr(flow_module.XiaomiQrLogin, "async_start", AsyncMock(return_value=new_code))
        result = await flow.async_step_xiaomi_qr({})
        assert not result["errors"] and flow._qr_state is new_code
        assert flow._qr_login is not login
        flow.async_remove()

    asyncio.run(run())


def test_xiaomi_manual_entry_and_reauthentication_show_missing_field(flow_module):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = "xiaomi"
        entry = {"cookie": "Cookie: cUserId=demo"}
        result = await flow.async_step_credentials(entry)
        assert result["errors"] == {"base": "xiaomi_missing_token"}
        flow._reauth_entry = SimpleNamespace(title="demo")
        result = await flow.async_step_reauth_confirm(entry)
        assert result["errors"] == {"base": "xiaomi_missing_token"}
        flow.async_remove()

    asyncio.run(run())
