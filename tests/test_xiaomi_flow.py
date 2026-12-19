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


@pytest.mark.parametrize(("code", "expected"), [
    (4001, "xiaomi_parcel_4001"), ("401", "xiaomi_session_rejected"),
    (403, "xiaomi_session_rejected"),
])
def test_xiaomi_parcel_rejection_is_reported_without_retry(flow_module, monkeypatch, code, expected):
    async def run():
        providers = import_module(f"{flow_module.__package__}.providers")
        mock = AsyncMock(return_value=({"code": code, "message": "not for display"}, {}))
        monkeypatch.setattr(providers.XiaomiClient, "_request_json", mock)
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = "xiaomi"
        flow._qr_state = flow_module.QrState("sample", "NEW")
        login = flow_module.XiaomiQrLogin(flow._provider_session("xiaomi"))
        login._credentials = {"service_token": "demo", "user_id": "test"}
        flow._qr_login = login
        result = await flow.async_step_xiaomi_qr({})
        assert result["errors"] == {"base": expected}
        assert flow._qr_state is None and flow._qr_login is None
        mock.assert_awaited_once()
        result = await flow.async_step_credentials({"cookie": "serviceToken=demo; cUserId=test"})
        assert result["errors"] == {"base": expected}
        assert mock.await_count == 2
        flow.async_remove()

    asyncio.run(run())


@pytest.mark.parametrize(("status", "message"), [
    ("EXPIRED", "taobao_qr_expired"),
    ("LOCAL_TIMEOUT", "taobao_qr_timeout"),
    ("CANCELED", "qr_canceled"),
    ("ERROR", "qr_status_failed"),
    ("UNKNOWN", "qr_status_failed"),
    ("SCANED", "qr_not_confirmed"),
    ("SCANNED", "qr_not_confirmed"),
    ("NEW", "taobao_qr_waiting"),
])
def test_taobao_renews_only_on_expiry_or_local_timeout(flow_module, monkeypatch, status, message):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = "cainiao"
        flow._qr_state = flow_module.QrState("demo", "NEW")
        login = flow_module.TaobaoQrLogin(flow._provider_session("cainiao"))
        flow._qr_login = login
        login.async_check = AsyncMock(return_value=flow_module.QrState("demo", status))
        start = AsyncMock(return_value=flow_module.QrState("fresh", "NEW"))
        monkeypatch.setattr(flow_module.TaobaoQrLogin, "async_start", start)
        result = await flow.async_step_taobao_qr({})
        assert result["errors"] == {"base": message}
        if status in {"EXPIRED", "LOCAL_TIMEOUT"}:
            start.assert_awaited_once()
            assert flow._qr_state.code_content == "fresh"
        else:
            start.assert_not_awaited()
            assert (flow._qr_state is not None) == (status in {"NEW", "SCANED", "SCANNED"})
        flow.async_remove()

    asyncio.run(run())


@pytest.mark.parametrize("platform", ["taobao", "cainiao"])
@pytest.mark.parametrize("manual", [True, False])
def test_repeated_code_is_not_displayed_as_a_replacement(flow_module, monkeypatch, platform, manual):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = platform
        original = flow_module.QrState("first", "NEW")
        fresh = flow_module.QrState("second", "NEW")
        start = AsyncMock(side_effect=[original, original, fresh])
        check = AsyncMock(return_value=flow_module.QrState("first", "EXPIRED"))
        monkeypatch.setattr(flow_module.TaobaoQrLogin, "async_start", start)
        monkeypatch.setattr(flow_module.TaobaoQrLogin, "async_check", check)
        initial = await flow.async_step_taobao_qr()
        assert flow._qr_state is original
        duplicate = await flow.async_step_taobao_qr({"renew_qr": manual})
        assert duplicate["errors"] == {"base": "qr_repeated"}
        assert flow._qr_state is None and flow._qr_login is None
        assert initial["description_placeholders"]["qr_count"] == "1"
        assert duplicate["description_placeholders"]["qr_count"] == "1"
        assert start.await_count == 2
        assert check.await_count == int(not manual)
        next_form = await flow.async_step_taobao_qr({})
        assert flow._qr_state is fresh
        assert next_form["description_placeholders"]["qr_count"] == "2"
        assert not next_form["errors"]
        check.return_value = fresh
        pending = await flow.async_step_taobao_qr({})
        assert pending["errors"] == {"base": "taobao_qr_waiting"}
        assert pending["description_placeholders"]["qr_count"] == "2"
        assert start.await_count == 3
        flow.async_remove()
        assert not flow._shown_codes

    asyncio.run(run())


@pytest.mark.parametrize("platform", ["cainiao", "taobao", "xiaomi"])
@pytest.mark.parametrize("reauth", [True, False])
@pytest.mark.parametrize("has_code", [True, False])
def test_cookie_switch_takes_priority_over_refresh_and_confirmation(
    flow_module, platform, reauth, has_code
):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = object()
        flow._platform = platform
        flow._account_name = "Demo"
        if reauth:
            flow._reauth_entry = SimpleNamespace(title="Demo")
        login_cls = flow_module.XiaomiQrLogin if platform == "xiaomi" else flow_module.TaobaoQrLogin
        login = login_cls(flow._provider_session(platform))
        login.async_start = AsyncMock()
        login.async_check = AsyncMock()
        flow._qr_login = login
        if has_code:
            flow._qr_state = flow_module.QrState("mock-code", "NEW")
        fn = flow.async_step_xiaomi_qr if platform == "xiaomi" else flow.async_step_taobao_qr
        result = await fn({"use_cookie": True, "renew_qr": True})
        assert result["step_id"] == ("reauth_confirm" if reauth else "credentials")
        assert result["description_placeholders"]["account_name"] == "Demo"
        login.async_start.assert_not_awaited()
        login.async_check.assert_not_awaited()
        assert flow._qr_login is None and flow._qr_state is None
        flow.async_remove()

    asyncio.run(run())


@pytest.mark.parametrize("platform", ["cainiao", "taobao", "xiaomi", "jd", "pdd"])
@pytest.mark.parametrize("reauth", [False, True])
def test_cookie_first_on_add_and_reauth(flow_module, platform, reauth, monkeypatch):
    async def run():
        flow = flow_module.GuoTraceConfigFlow()
        entry = SimpleNamespace(title="Demo", data={"platform": platform})
        flow.context = {"entry_id": "demo"}
        flow.hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: entry))
        flow.async_step_taobao_qr = AsyncMock(return_value="taobao")
        flow.async_step_xiaomi_qr = AsyncMock(return_value="xiaomi")
        flow.async_step_web_login = AsyncMock(return_value="web")
        flow._async_create_provider_entry = AsyncMock(return_value="created")
        flow._async_finish_reauth = AsyncMock(return_value="updated")
        if reauth:
            form = await flow.async_step_reauth({})
            submit = flow.async_step_reauth_confirm
        else:
            form = await flow.async_step_user({"platform": platform, "account_name": "Demo"})
            submit = flow.async_step_credentials
        assert form["step_id"] == ("reauth_confirm" if reauth else "credentials")
        assert form["description_placeholders"]["account_name"] == "Demo"
        assert (await submit({}))["errors"] == {"cookie": "cookie_required"}
        web = platform in {"jd", "pdd"}
        alt, invalid = ("use_web_login", "use_experimental_qr") if web else (
            "use_experimental_qr", "use_web_login"
        )
        assert (await submit({"cookie": "  ", invalid: True}))["errors"] == {"cookie": "cookie_required"}
        parser = MagicMock(return_value={"cookie": "sample"})
        monkeypatch.setattr(flow_module, "_credential_data", parser)
        assert await submit({"cookie": "sample", alt: True}) == ("updated" if reauth else "created")
        parser.side_effect = flow_module.CainiaoAuthError("rejected")
        assert (await submit({"cookie": "bad", alt: True}))["errors"] == {"base": "invalid_auth"}
        for method in (flow.async_step_taobao_qr, flow.async_step_xiaomi_qr, flow.async_step_web_login):
            method.assert_not_awaited()
        assert await submit({alt: True}) == ("web" if web else "xiaomi" if platform == "xiaomi" else "taobao")
        assert parser.call_count == 2
        flow.async_remove()

    asyncio.run(run())


def test_fengchao_skips_cookie_and_qr(flow_module):
    flow = flow_module.GuoTraceConfigFlow()
    flow.async_step_fengchao = AsyncMock(return_value="sms")
    result = asyncio.run(flow.async_step_user({"platform": "fengchao", "account_name": "Demo"}))
    assert result == "sms"



def test_official_paste_diagnostics(flow_module):
    parse = lambda name, text: flow_module._credential_data(name, {"cookie": text})
    request = "curl 'https://h5api.m.taobao.com/example' -H 'Cookie: unb=mock; cookie2=sample' --data 'never'"
    for name in ("taobao", "cainiao"):
        assert parse(name, request) == {"cookie": "unb=mock; cookie2=sample"}
    assert parse("jd", "Cookie：pin=demo; thor=sample") == {"cookie": "pin=demo; thor=sample"}
    for name, value, expected in (
        ("taobao", request.replace("taobao.com", "taobao.com.invalid"), "web_wrong_site"),
        ("cainiao", "random=abc", "web_taobao_incomplete"),
        ("jd", "pt_key=demo", "web_jd_incomplete"),
        ("jd", "pt_key=demo; pt_pin=a; pin=b; thor=demo", "web_mixed_accounts"),
    ):
        with pytest.raises(flow_module.SessionImportError) as exc:
            parse(name, value)
        assert flow_module._flow_error(exc.value) == expected and value not in str(exc.value)


@pytest.mark.parametrize("platform", ["jd","pdd","cainiao"])
def test_095_manual_session_refresh_reuses_existing_entry(flow_module,platform):
    async def run():
        flow=flow_module.GuoTraceConfigFlow()
        entry=SimpleNamespace(domain=flow_module.DOMAIN,title="demo",data={"platform":platform})
        flow.context={"entry_id":"example"}
        flow.hass=SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _:entry))
        result=await flow.async_step_reconfigure()
        assert result["step_id"]=="reauth_confirm"
        assert flow._reauth_entry is entry and flow._platform==platform
        entry.domain="foreign"
        flow.async_abort=lambda **kw: kw
        assert (await flow.async_step_reconfigure())["reason"]=="reauth_failed"
    asyncio.run(run())


@pytest.mark.parametrize("platform", ["cainiao", "taobao", "jd", "pdd", "xiaomi", "fengchao"])
def test_first_screen_contract(flow_module, platform):
    """All entry points use the same direct, provider-specific official page."""
    import json
    from pathlib import Path

    request = {
        "cainiao": "h5api.m.taobao.com", "taobao": "h5api.m.taobao.com",
        "pdd": "orders.html", "jd": "list.action", "xiaomi": "cUserId",
    }
    expected = {
        "cainiao": "https://h5.m.taobao.com/mlapp/olist.html",
        "taobao": "https://h5.m.taobao.com/mlapp/olist.html",
        "pdd": "https://mobile.yangkeduo.com/orders.html",
        "jd": "https://order.jd.com/center/list.action",
        "xiaomi": "https://account.xiaomi.com/",
        "fengchao": "https://www.fcbox.com/",
    }
    paths = Path(flow_module.__file__).parent
    for language, file in [("zh-Hans", paths / "strings.json"),
                           ("zh-Hans", paths / "translations/zh-Hans.json"),
                           ("en", paths / "translations/en.json")]:
        doc = json.loads(file.read_text(encoding="utf-8"))
        entry = SimpleNamespace(title="Demo", domain="guotrace", data={"platform": platform})
        flow = flow_module.GuoTraceConfigFlow()
        flow.hass = SimpleNamespace(
            config=SimpleNamespace(language=language),
            config_entries=SimpleNamespace(async_get_entry=lambda _: entry),
        )
        flow.context = {"entry_id": "test"}
        forms = [asyncio.run(flow.async_step_user({"platform": platform}))]
        if platform != "fengchao":
            assert forms[0]["description_placeholders"]["account_name"] == flow_module.PROVIDERS[platform]["default_account"]
            forms.append(asyncio.run(flow.async_step_credentials({})))
            assert forms[-1]["errors"] == {"cookie": "cookie_required"}
        forms.extend([asyncio.run(flow.async_step_reconfigure()), asyncio.run(flow.async_step_reauth({}))])
        if platform in ("pdd", "jd"):
            forms.append(asyncio.run(flow.async_step_web_login()))
        for form in forms:
            values = form["description_placeholders"]
            step = doc["config"]["step"][form["step_id"]]
            text = step["description"].format(**values)
            assert f"]({expected[platform]})" in text
            if platform=="cainiao":
                assert ("淘宝订单（菜鸟物流）" if language=="zh-Hans" else "Taobao orders for Cainiao") in text
                assert "打开菜鸟官网" not in text
            if platform != "fengchao":
                assert request[platform] in text and "F12" in text and "Cookie" in text
                assert ("cUserId" in text) == (platform == "xiaomi")
                assert ("PDDAccessToken" in text) == (platform == "pdd")
            else:
                assert "F12" not in text and "cookie" not in step["data"]
        for key in ("taobao_qr", "xiaomi_qr", "fengchao_sms", "reauth_fengchao_sms"):
            assert "]({login_url})" in doc["config"]["step"][key]["description"]
        assert set(doc["selector"]["parcel_attributes"]["options"]) == {"counts", "masked", "full"}
        assert "pending_shipment" in doc["entity"]["sensor"]


def test_pdd_shortcut_supports_request_or_cookie_without_switch(flow_module):
    text = "PDDAccessToken=sample; pdd_user_id=demo; other=unused"
    link = "https://mobile.yangkeduo.com/orders.html"
    req = f"curl '{link}' -H 'Cookie: {text}'"
    for raw in (req, "Cookie: " + text, text):
        assert flow_module._credential_data("pdd", {"cookie": raw}) == {
            "access_token": "sample", "cookie": "PDDAccessToken=sample; pdd_user_id=demo",
        }
    with pytest.raises(flow_module.SessionImportError, match="web_wrong_site"):
        flow_module._credential_data("pdd", {"cookie": req.replace("yangkeduo.com", "example.org")})
    assert flow_module._credential_data("pdd", {"cookie": "sample=="}) == {"access_token": "sample=="}
    assert flow_module._flow_error(flow_module.StationServiceUnavailable("test")) == "pdd_station_unavailable"


def test_expired_pdd_and_incomplete_cainiao_reauth(flow_module, monkeypatch):
    assert flow_module._import_error("pdd", flow_module.CainiaoSessionExpired()) == "pdd_session_expired"
    flow = flow_module.GuoTraceConfigFlow()
    flow._platform = "cainiao"
    flow._reauth_entry = SimpleNamespace(data={"account_id": "original"})
    flow._provider_session = MagicMock()
    flow.async_update_reload_and_abort = MagicMock()
    monkeypatch.setattr(flow_module, "async_validate_provider", AsyncMock(
        return_value=SimpleNamespace(account_id="other")))
    with pytest.raises(flow_module.SessionImportError) as exc:
        asyncio.run(flow._async_finish_reauth({"cookie": "lgc=PRIVATE"}))
    assert flow_module._import_error("cainiao", exc.value) == "cainiao_identity_incomplete"
    with pytest.raises(ValueError, match="wrong_account"):
        asyncio.run(flow._async_finish_reauth({"cookie": "unb=other"}))
    flow.async_update_reload_and_abort.assert_not_called()


def test_jd_redirect_has_distinct_login_message(flow_module):
    error = flow_module.JdInternationalRedirect("test")
    assert flow_module._import_error("jd", error) == "jd_international_redirect"
    assert flow_module._flow_error(error) == "jd_international_redirect"


def test_jd_standby_sessions_are_opt_in_and_not_mixed(flow_module):
    unpack = flow_module._credential_data
    user = {"cookie":"pin=demo; thor=sample", "jd_backup_cookie":"pt_pin=demo; pt_key=sample2"}
    parsed = unpack("jd", user)
    assert parsed["cookie"] == user["cookie"] and "sample2" in parsed["jd_backup_cookie"]
    assert unpack("jd", dict(user, jd_backup_cookie="")) == {"cookie":user["cookie"]}
    for value, code in [("pt_pin=other; pt_key=b","web_mixed_accounts"), (user["cookie"], "jd_backup_kind")]:
        with pytest.raises(flow_module.SessionImportError) as exc:
            unpack("jd", dict(user,jd_backup_cookie=value))
        assert exc.value.code == code
    assert "jd_backup_cookie" not in unpack("pdd",dict(user,cookie="demo"))


def test_hk_origin_is_required_and_missing_pin_is_not_fabricated(flow_module):
    unpack = flow_module._credential_data
    primary = "pin=example; thor=domestic"
    request = "curl 'https://order.jd.hk/center/list.action?ignore=1' -b 'thor=listing' -H 'extra: omit'"
    fields = {"cookie":primary,"jd_hk_request":request}
    assert unpack("jd", fields) == {"cookie":primary,"jd_hk_cookie":"thor=listing"}
    for bad in ("thor=listing", request.replace("order.jd.hk","order.jd.com"),
                request.replace("https:", "http:"), request.replace("order.jd.hk","order.jd.hk.evil.invalid"),
                request.replace("list.action","other"), request.replace("thor=listing","pin=wrong; thor=listing"),
                request.replace("order.jd.hk","other@order.jd.hk")):
        with pytest.raises(flow_module.SessionImportError):
            unpack("jd", dict(fields,jd_hk_request=bad))
    for updated in ({"cookie":"pt_pin=example; pt_key=mobile"},
                    {"jd_backup_cookie":"pt_pin=example; pt_key=mobile"}):
        with pytest.raises(flow_module.SessionImportError):
            unpack("jd", dict(fields, **updated))


@pytest.mark.parametrize("stage", ["list", "detail"])
def test_jd_page_login_error_reaches_configuration_form(flow_module, stage):
    error = flow_module.JdPageLoginRequired(stage)
    assert flow_module._import_error("jd", error) == f"jd_hk_{stage}_login"


@pytest.mark.parametrize("prefix", ["curl --url ", "curl.exe --url=", "curl ", "curl --url \\\n "])
def test_hk_desktop_pair_keeps_only_desktop_fields_and_fixed_sources(flow_module, prefix):
    pair = {
        "cookie": prefix + "'https://details.jd.com/normal/item.action?orderid=987654' "
                  "-H 'Cookie: pin=example; thor=details; pt_key=omit; pt_pin=example; pt_st=omit'",
        "jd_hk_request": prefix + "'https://order.jd.hk/center/list.action' "
                         "-b 'thor=listing; pt_key=omit; pt_pin=example; pt_token=omit; pt_st=omit'",
    }
    assert flow_module._credential_data("jd", pair) == {
        "cookie":"pin=example; thor=details", "jd_hk_cookie":"thor=listing", "jd_details_only":True,
    }
    for changed in (
        {"cookie":pair["cookie"].replace("item.action", "other")},
        {"cookie":pair["cookie"].replace("pt_pin=example","pt_pin=second")},
        {"jd_hk_request":pair["jd_hk_request"].replace("pt_pin=example","pt_pin=second")},
        {"jd_hk_request":pair["jd_hk_request"] + " --url 'https://invalid.example/'"},
        {"jd_hk_request":pair["jd_hk_request"].replace("order.jd.hk","order.jd.hk.example")},
        {"jd_hk_request":""},
    ):
        with pytest.raises(flow_module.SessionImportError):
            flow_module._credential_data("jd", {**pair, **changed})


def test_hk_list_cannot_replace_a_detail_login_or_override_the_primary(flow_module):
    listing = "curl --url 'https://order.jd.hk/center/list.action' -b 'thor=listed; pt_key=omit; pt_pin=demo'"
    unpack = flow_module._credential_data
    assert unpack("jd", {"cookie":"pin=demo; thor=domestic", "jd_hk_request":listing}) == {
        "cookie":"pin=demo; thor=domestic", "jd_hk_cookie":"thor=listed"}
    with pytest.raises(flow_module.SessionImportError):
        unpack("jd", {"cookie":listing, "jd_hk_request":listing})
    with pytest.raises(flow_module.SessionImportError):
        unpack("jd", {"cookie":"pin=demo; thor=listed", "jd_hk_request":listing})


def test_jd_shared_field_requires_separately_scoped_requests(flow_module):
    unpack = flow_module._credential_data
    detail = "curl --url 'https://details.jd.com/normal/item.action' -b 'pin=demo; thor=sample; scope=detail'"
    listing = "curl --url 'https://order.jd.hk/center/list.action' -b 'thor=sample; scope=list'"
    expected = {"cookie":"pin=demo; thor=sample; scope=detail", "jd_hk_cookie":"thor=sample; scope=list",
                "jd_details_only":True}
    assert unpack("jd", {"cookie":detail, "jd_hk_request":listing}) == expected
    for primary, other in (
        (expected["cookie"], listing),
        (listing, listing),
        (detail.replace("/normal/item.action", "/normal/other"), listing),
        (detail.replace("details.jd.com", "unrelated.jd.com"), listing),
        (detail, listing.replace("scope=list", "scope=detail; pin=demo")),
        (detail, listing.replace("scope=list", "pin=other")),
        (detail, listing.replace("scope=list", "pt_pin=other")),
        (detail, listing.replace("scope=list", "pin=other; pin=demo")),
        (detail, listing.replace("scope=list", "thor=other")),
    ):
        with pytest.raises(flow_module.SessionImportError):
            unpack("jd", {"cookie":primary, "jd_hk_request":other})


@pytest.mark.parametrize("extra", ["pin=other; pin=demo", "pt_pin=other; pt_pin=demo", "thor=other"])
def test_jd_shared_identity_cannot_be_shadowed_by_a_duplicate(flow_module, extra):
    listing = "curl --url 'https://order.jd.hk/center/list.action' -b 'thor=example; " + extra + "'"
    with pytest.raises(flow_module.SessionImportError) as err:
        flow_module._credential_data("jd", {"cookie":"pin=demo; thor=desktop", "jd_hk_request":listing})
    assert err.value.code == "jd_hk_pair"


@pytest.mark.parametrize("platform", ["taobao", "cainiao"])
def test_web_import_token_update_is_not_explicit_session_expiry(flow_module, platform):
    assert flow_module._import_error(platform,flow_module.CainiaoTokenError("private")) == "web_token_refresh"
    assert flow_module._import_error(platform,flow_module.CainiaoSessionExpired("private")) == "web_taobao_rejected"
