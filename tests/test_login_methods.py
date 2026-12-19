"""Isolated service, identity, and response-shape tests. No real accounts."""

import asyncio
from http.cookies import SimpleCookie
from importlib import import_module
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiohttp import SocketTimeoutError
from multidict import CIMultiDict
import pytest


@pytest.fixture
def modules(qr_login):
    return SimpleNamespace(**{
        key: import_module(f"{qr_login.__package__}.{key}")
        for key in ("xiaomi_qr", "web_login", "providers", "api")
    })


@pytest.mark.asyncio
async def test_pdd_rotations_stay_on_their_own_host_after_restart(modules):
    p = modules.providers
    data = {"cookie": "PDDAccessToken=original; pdd_user_id=12"}
    body = b'rawData={"ordersStore":{"uid":"12","currentType":2,"orders":[]}}'
    orders = MockResponse(body)
    orders.headers = {"Set-Cookie":"PDDAccessToken=orders; Path=/; Domain=.yangkeduo.com"}
    client = p.PinduoduoClient(MockSession(orders), data)
    assert await client._orders(2) == []
    client._request_json = AsyncMock(return_value=(
        {"success":True}, {"Set-Cookie":"PDDAccessToken=pickup; Path=/; Domain=.pinduoduo.com"}
    ))
    await client._call("/sample", None)
    assert "orders" not in client._request_json.call_args.kwargs["headers"]["Cookie"]
    restored = p.PinduoduoClient(MockSession(MockResponse(body)), client.credential_updates)
    assert restored.account_id == client.account_id
    await restored._orders(2)
    assert "PDDAccessToken=orders" in restored._session.calls[0][1]["headers"]["Cookie"]
    restored._request_json = AsyncMock(return_value=({"success":True}, {}))
    await restored._call("/sample", None)
    sent = restored._request_json.call_args.kwargs["headers"]
    assert sent["AccessToken"] == "pickup" and "PDDAccessToken=pickup" in sent["Cookie"]


@pytest.mark.asyncio
async def test_xiaomi_rotation_and_identity_checks(modules):
    p = modules.providers
    client = p.XiaomiClient(None, {"service_token":"before", "user_id":"same"})
    for line, expected in [
        ("serviceToken=ignore; Path=/; Domain=.example.org", "before"),
        ("serviceToken=ignore; Path=/private", "before"),
        ("serviceToken=after; Path=/; Secure", "after"),
    ]:
        client._request_json = AsyncMock(return_value=({"code":0, "data":{}}, {"Set-Cookie":line}))
        await client._post("/sample", {})
        assert client.credential_updates["service_token"] == expected
    headers = CIMultiDict([("Set-Cookie","serviceToken=bad; Path=/"), ("Set-Cookie","cUserId=other; Path=/")])
    client._request_json = AsyncMock(return_value=({"code":0, "data":{}}, headers))
    with pytest.raises(p.CainiaoAuthError):
        await client._post("/sample", {})
    assert client.credential_updates["service_token"] == "after"
    assert p.XiaomiClient(None, client.credential_updates).account_id == client.account_id


class MockResponse:
    def __init__(self, payload, status=200, cookie=""):
        self.status = status
        self.cookies = SimpleCookie(cookie)
        self.headers = {}
        self.charset = "utf-8"
        self.payload = payload
        self.content = SimpleNamespace(iter_chunked=self.chunks)

    async def read(self):
        return self.payload if isinstance(self.payload, bytes) else json.dumps(self.payload).encode()

    async def chunks(self, size):
        yield b"&&&START&&&"
        yield await self.read()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass


class MockSession:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((str(url), kwargs))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        response.url = url
        return response


def mi_responses():
    return (
        MockResponse(
            {"code": 70016, "location": "https://account.xiaomi.com/fe/service/login?sid=assistant&callback=https%3A%2F%2Fapi.assistant.miui.com%2Fsts"},
            cookie="deviceId=sample; Domain=account.xiaomi.com; Secure; Path=/",
        ),
        MockResponse({
            "code": 0,
            "loginUrl": "https://c3.account.xiaomi.com/longPolling/login?sid=assistant&ticket=sample",
            "lp": "https://c3.lp.account.xiaomi.com/lp/s?k=example",
            "timeout": 300,
        }),
    )


def test_xiaomi_pending_confirm_and_only_persist_service_credentials(modules):
    async def run():
        session = MockSession(
            *mi_responses(),
            SocketTimeoutError(),
            MockResponse({
                "code": 0, "cUserId": "sample-id", "passToken": "never-store",
                "location": "https://api.assistant.miui.com/sts?ticket=sample",
                "nonce": 1, "ssecurity": "sample-secret",
            }),
            MockResponse({}, status=302, cookie="assistant_serviceToken=example; Secure"),
        )
        login = modules.xiaomi_qr.XiaomiQrLogin(session)
        assert (await login.async_start()).status == "NEW"
        assert len(session.calls) == 3  # Poll already open before Submit.
        assert (await login.async_check()).status == "CONFIRMED"
        assert (await login.async_check()).status == "CONFIRMED"
        assert login.credentials == {"service_token":"example", "user_id":"sample-id"}
        assert len(session.calls) == 5
        assert "clientSign=" in session.calls[-1][0]
        assert not session.calls[-1][1]["cookies"]
        assert all(not call[1]["allow_redirects"] for call in session.calls)
    asyncio.run(run())


@pytest.mark.parametrize("field, bad", [
    ("loginUrl", "https://account.xiaomi.com.other.invalid/longPolling/login?sid=assistant"),
    ("lp", "http://account.xiaomi.com/lp/s?k=x"),
    ("lp", "https://account.xiaomi.com@elsewhere.invalid/lp/s?k=x"),
    ("lp", "https://account.xiaomi.com:81/lp/s?k=x"),
])
def test_reject_untrusted_qr_or_poll(modules, field, bad):
    async def run():
        responses = mi_responses()
        responses[1].payload[field] = bad
        login = modules.xiaomi_qr.XiaomiQrLogin(MockSession(*responses))
        with pytest.raises(modules.api.CainiaoResponseError):
            await login.async_start()
    asyncio.run(run())


def test_xiaomi_expiry_and_untrusted_callback(modules):
    async def run():
        session = MockSession(*mi_responses(), MockResponse({"code": 0, "location": "https://other.invalid/"}))
        login = modules.xiaomi_qr.XiaomiQrLogin(session)
        await login.async_start()
        with pytest.raises(modules.api.CainiaoResponseError):
            await login.async_check()
        login._expires = 0
        assert (await login.async_check()).status == "EXPIRED"
        assert len(session.calls) == 3
    asyncio.run(run())


def test_xiaomi_actual_numeric_zero_and_encrypted_listing(modules):
    client = modules.providers.XiaomiClient(None, {"service_token":"example","user_id":"sample-id"})
    row = {"name":"示例快递", "mailNo":"TEST1234567", "state":"运输中", "details":[{"desc":"已发往下一站"}]}
    payload = {"code":0, "data":client._encrypt(json.dumps({"expressList":[row]}))}
    client._request_json = AsyncMock(return_value=(payload, {}))
    snapshot = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
    assert snapshot.counts["in_transit"] == 1
    assert snapshot.parcels[0].carrier == "示例快递"
    assert snapshot.parcels[0].latest_event == "已发往下一站"
    client._request_json = AsyncMock(return_value=({"status":{"code":0}, "data":{"info":{"list":[]}}}, {}))
    assert asyncio.run(client._list()) == []
    client._request_json = AsyncMock(return_value=({"code":4001,"status":{"code":0}}, {}))
    with pytest.raises(modules.api.CainiaoAuthError):
        asyncio.run(client._list())
    client._request_json = AsyncMock(return_value=({"code":"0","data":{}}, {}))
    with pytest.raises(modules.api.CainiaoResponseError):
        asyncio.run(client._list())


@pytest.mark.parametrize(("header", "expected"), [
    ("assistant_serviceToken=; serviceToken=sample==; cUserId=example", "sample=="),
    ("serviceToken=other; assistant_serviceToken=assistant; cUserId=example", "assistant"),
])
def test_xiaomi_import_keeps_only_service_fields(modules, header, expected):
    client = modules.providers.XiaomiClient(None, {"cookie": header + "; ignored=discard"})
    assert client.credential_updates == {
        "service_token": expected, "user_id": "example", "phone_numbers": []
    }


@pytest.mark.parametrize(("header", "code"), [
    ("serviceToken=example", "xiaomi_missing_user"),
    ("cUserId=example", "xiaomi_missing_token"),
    ("other=example", "xiaomi_missing_both"),
])
def test_xiaomi_incomplete_import_is_local_and_redacted(modules, header, code):
    with pytest.raises(modules.api.CainiaoAuthError) as exc:
        modules.providers.XiaomiClient(None, {"cookie": header})
    assert str(exc.value) == code


def test_xiaomi_rejected_session_is_distinct_from_incomplete_import(modules):
    client = modules.providers.XiaomiClient(None, {"cookie": "cUserId=example; serviceToken=demo"})
    client._request_json = AsyncMock(return_value=({"code": 4001}, {}))
    with pytest.raises(modules.providers.XiaomiSessionRejected):
        asyncio.run(client.async_validate())
    client._request_json.assert_awaited_once()
    client._list = AsyncMock(side_effect=modules.api.CainiaoVerificationRequired("verification"))
    with pytest.raises(modules.api.CainiaoVerificationRequired):
        asyncio.run(client.async_validate())


@pytest.mark.parametrize("source", [
    "Cookie: pin=abc; thor=abc==; ignore=no",
    "pin=abc; thor=abc==; ignore=no",
    "curl 'https://order.jd.com/center/list.action' -b 'ignore=no; thor=abc==; pin=abc'",
    'curl ^"https://order.jd.com/center/list.action^" ^\r\n  -H ^"cookie: thor=abc==; pin=abc^"',
])
def test_jd_desktop_quick_import(modules, source):
    parsed = modules.web_login.import_session("jd", source)
    assert set(parsed) == {"cookie"}
    assert "curl" not in parsed["cookie"]
    assert modules.api.parse_cookie_header(parsed["cookie"])["thor"] == "abc=="
    assert ("ignore=no" in parsed["cookie"]) == ("ignore=no" in source)


def test_session_identity_and_scope(modules):
    parse = modules.web_login.import_session
    identity = modules.providers.web_account_id
    desktop = parse("jd", "pin=abc; thor=token1")
    mobile = parse("jd", "pt_pin=abc; pt_key=token2")
    assert identity("jd", desktop) == identity("jd", mobile)
    assert identity("jd", desktop) != identity("jd", parse("jd", "pin=xyz; thor=token1"))
    pdd = parse("pdd", "AccessToken: example==\nCookie: pdd_user_id=12345; ignore=no")
    assert pdd == {"cookie":"PDDAccessToken=example==; pdd_user_id=12345","access_token":"example=="}
    assert identity("pdd", pdd) == identity("pdd", parse("pdd","PDDAccessToken=new; pdduid=12345"))
    for text in ["curl 'https://jd.com.bad.invalid/' -b 'pin=abc; thor=xyz'",
                 "curl 'http://jd.com/' -b 'pin=abc; thor=xyz'",
                 "Cookie: PDDAccessToken=test", "Cookie: pt_key=partial"]:
        with pytest.raises(modules.api.CainiaoAuthError):
            parse("jd", text)


def test_pdd_rejects_shell_and_accepts_real_empty_result(modules):
    client = modules.providers.PinduoduoClient(None, {"access_token":"sample"})
    client._call = AsyncMock(return_value={"result":{}})
    with pytest.raises(modules.api.CainiaoResponseError):
        asyncio.run(client.async_validate())
    client._call = AsyncMock(return_value={"result":{"combine_list":[{"list":[{"unrecognized":1}]}]}})
    with pytest.raises(modules.api.CainiaoResponseError):
        asyncio.run(client.async_validate())
    client._call = AsyncMock(return_value={"result":{"combine_list":[]}})
    assert asyncio.run(client.async_validate()).account_id


def test_jd_separates_sign_in_from_readable_orders(modules):
    session = MockSession(MockResponse(b"<html>generic</html>"), MockResponse(b"<script src='orderList.js'></script>"))
    client = modules.providers.WebOrderClient(session, "jd", {"cookie":"pin=test; thor=sample"})
    with pytest.raises(modules.api.CainiaoResponseError):
        asyncio.run(client.async_validate())
    snapshot = asyncio.run(client.async_fetch_snapshot("me",detail_limit=0))
    assert snapshot.partial and not snapshot.parcels and "未知" in snapshot.warning
    assert not session.calls[0][1]["allow_redirects"]


def test_mobile_jd_needs_login_not_just_http_200(modules):
    session = MockSession(MockResponse(b"<html>no login required</html>"))
    client = modules.providers.WebOrderClient(session, "jd", {"cookie":"pt_pin=test; pt_key=sample"})
    client._request_json = AsyncMock(return_value=({"islogin":"0"}, {}))
    with pytest.raises(modules.api.CainiaoAuthError):
        asyncio.run(client.async_validate())
    assert session.calls == []


def _jd_response(*cookies, html="我的订单 运单号：SAMPLE123456", status=200):
    response = MockResponse(html.encode(), status=status)
    response.headers = CIMultiDict(("Set-Cookie", line) for line in cookies)
    return response


def test_jd_authenticated_rotation_is_account_scoped_and_survives_reload(modules):
    client_type = modules.providers.WebOrderClient
    original = {"cookie":"pin=test%2B1; thor=original; preference=saved"}
    other = client_type(None, "jd", {"cookie":"pin=other; thor=independent"})
    session = MockSession(_jd_response(
        "pin=test+1; Domain=.jd.com; Path=/",
        "thor=updated%2Ftest==; Domain=.jd.com; Path=/; Max-Age=900; Secure; HttpOnly",
        "preference=ignore; Domain=jd.com; Path=/", "extra=ignore; Domain=jd.com; Path=/",
    ), _jd_response())
    first = client_type(session, "jd", original)
    snapshot = asyncio.run(first.async_fetch_snapshot("test", detail_limit=0))
    assert len(snapshot.parcels) == 1
    assert "updated%2Ftest" not in repr(snapshot)
    assert first.credential_updates == {"cookie":"pin=test%2B1; thor=updated%2Ftest==; preference=saved"}
    assert other.credential_updates == {"cookie":"pin=other; thor=independent"}
    restored = client_type(session, "jd", first.credential_updates)
    validation = asyncio.run(restored.async_validate())
    assert session.calls[-1][1]["headers"]["Cookie"] == first.credential_updates["cookie"]
    assert validation.credentials == first.credential_updates and validation.account_id == first.account_id


@pytest.mark.parametrize("state", ["orders", "empty", "login", "limited", "check", "unavailable", "incomplete"])
def test_private_browser_scoped_no_double_requests(modules, monkeypatch, state):
    provider = modules.providers
    profile = provider.jd_profile_key("a")
    assert len(profile) == 64 and profile != provider.jd_profile_key("b")
    original = {"cookie": "pin=demo; thor=original"}
    session = MockSession()
    render = MagicMock(return_value={"state":state, "rows":[
        {"title":"sample","status":"已发货","codes":["DEMO12345678"]}] if state=="orders" else []})
    monkeypatch.setattr(provider, "_render_orders", render)
    for _ in range(2):
        client = provider.WebOrderClient(session, "jd", original)
        client.browser_profile = profile
        if state in ("orders","empty"):
            snapshot = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0))
            assert len(snapshot.parcels) == int(state=="orders")
            assert profile not in repr(snapshot)
        else:
            with pytest.raises({"login":provider.JdLoginRequired, "limited":modules.api.CainiaoRateLimitError,
                                "check":modules.api.CainiaoVerificationRequired}.get(
                                    state, modules.api.CainiaoResponseError)):
                asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0))
        assert client.credential_updates == original
    assert not session.calls and render.call_count == 2
    assert all(c.args[1]["profile"] == profile for c in render.call_args_list)
    render.return_value = {"state":"removed"}
    assert asyncio.run(provider.clear_jd_profile("a"))
    assert render.call_args.args[1] == {"profile":profile,"remove_profile":True}


def test_private_profile_only_for_supported_domestic_desktop(modules, monkeypatch):
    provider = modules.providers
    render = MagicMock(return_value={"state":"unsupported"})
    monkeypatch.setattr(provider,"_render_orders",render)
    session=MockSession(_jd_response())
    client=provider.WebOrderClient(session,"jd",{"cookie":"pin=demo; thor=sample"})
    client.browser_profile = provider.jd_profile_key("a")
    assert asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0)).parcels
    assert client.profile_state == "unavailable" and len(session.calls)==1
    provider._render_jd({}, 0, "mobile", profile=client.browser_profile)
    assert "profile" not in render.call_args.args[1]


def test_partitioned_and_control_characters_are_never_flattened(modules):
    client=modules.providers.WebOrderClient(None,"jd",{"cookie":"pin=demo; thor=sample"})
    for attrs in ("; Partitioned; Secure", ";\r\nPriority=High"):
        line="thor=replacement; Domain=jd.com; Path=/"+attrs
        assert client._renewal(client._cookie,{"Set-Cookie":line})==client._cookie


def test_browser_seed_does_not_overwrite_site_updates_or_export_values(modules):
    pytest.importorskip("select")
    page_type = import_module(f"{modules.api.__package__}.browser").Page
    page = object.__new__(page_type)
    page.private_profile = True
    page.attach = MagicMock()
    def response(name, **kwargs):
        if name == "Network.getCookies":
            assert kwargs["urls"] == ["https://order.jd.com/center/list.action"]
            return {"cookies":[{"name":"pin","value":"demo"}, {"name":"thor","value":"server-update"}]}
    page.command = MagicMock(side_effect=response)
    page.open_jd({"pin":"demo","thor":"initial","pref":"test"})
    seed = next(c for c in page.command.call_args_list if c.args[0] == "Network.setCookies")
    assert [item["name"] for item in seed.kwargs["cookies"]] == ["pref"]
    assert "server-update" not in repr(page.command.call_args_list)
    page.command.reset_mock()
    with pytest.raises(ValueError):
        page.open_jd({"pin":"different","thor":"initial"})
    assert not any(c.args[0] in ("Page.navigate", "Network.setCookies") for c in page.command.call_args_list)


@pytest.mark.parametrize("parent,key", [("/", "a"*64), ("/var/tmp","../bad"), ("/var/tmp","")])
def test_browser_profiles_never_take_arbitrary_paths(modules, parent, key):
    browser = import_module(f"{modules.api.__package__}.browser")
    with pytest.raises(ValueError):
        browser.profile_dir(parent, key, remove=True)


@pytest.mark.parametrize("line", [
    "thor=other; Domain=invalid.example; Path=/", "thor=other; Path=/",
    "thor=other; Domain=order.jd.com; Path=/", "thor=other; Domain=jd.com; Path=/center",
    "thor=other; Domain=jd.com; Path=/; Max-Age=invalid", "pt_key=other; Domain=jd.com; Path=/",
    'thor="abc;def"; Domain=.jd.com; Path=/', "extra=ignore; Domain=jd.com; Path=/",
])
def test_jd_does_not_expand_cookie_scope(modules, line):
    data = {"cookie":"pin=sample; thor=original"}
    client = modules.providers.WebOrderClient(MockSession(_jd_response(line)), "jd", data)
    assert asyncio.run(client.async_validate()).credentials == data


@pytest.mark.parametrize("line", [
    "pin=wrong; Domain=jd.com; Path=/", "thor=deleted; Domain=jd.com; Path=/",
    "thor=gone; Domain=jd.com; Path=/; Max-Age=0",
    "thor=gone; Domain=jd.com; Path=/; Expires=Wed, 01 Jan 2020 00:00:00 GMT",
])
def test_jd_explicit_logout_and_identity_changes_require_reauth(modules, line):
    data = {"cookie":"pin=sample; thor=original"}
    client = modules.providers.WebOrderClient(MockSession(_jd_response(line)), "jd", data)
    with pytest.raises(modules.api.CainiaoAuthError) as failure:
        asyncio.run(client.async_validate())
    assert isinstance(failure.value, modules.providers.AccountMismatch) == line.startswith("pin=")
    assert client.credential_updates == data


def test_jd_login_required_is_distinct_from_challenge_on_http_401(modules):
    for text, expected in [("", modules.providers.JdLoginRequired),
                           ("请完成验证", modules.api.CainiaoVerificationRequired)]:
        client = modules.providers.WebOrderClient(
            MockSession(_jd_response(html=text, status=401)), "jd", {"cookie": "pin=sample; thor=original"}
        )
        with pytest.raises(expected):
            asyncio.run(client.async_fetch_snapshot("sample", detail_limit=0))


@pytest.mark.parametrize("state", ["empty","orders","login","check","unavailable","blocked"])
def test_jd_desktop_waits_for_rendered_orders_before_committing(modules, monkeypatch, state):
    data = {"cookie":"pin=sample; thor=original"}
    response = _jd_response("thor=renewed; Domain=jd.com; Path=/", html="orderList")
    client = modules.providers.WebOrderClient(MockSession(response), "jd", data)
    def render(cookies, _limit):
        assert cookies == {"pin":"sample","thor":"renewed"}
        return {"state":"orders" if state == "blocked" else state,
                "details_blocked":state == "blocked", "rows":[{"title":"example","status":"已完成"}]}
    monkeypatch.setattr(modules.providers, "_render_jd", render)
    if state in {"login","check"}:
        with pytest.raises(modules.api.CainiaoError):
            asyncio.run(client.async_fetch_snapshot("me",detail_limit=1))
    else:
        asyncio.run(client.async_fetch_snapshot("me",detail_limit=1))
    expected = "renewed" if state in {"empty","orders"} else "original"
    assert client.credential_updates == {"cookie":"pin=sample; thor=" + expected}


@pytest.mark.parametrize("status", [200,401,403,429,503])
def test_jd_mobile_rotation_is_staged_until_order_response(modules, status):
    data = {"cookie":"pt_pin=demo; pt_key=initial"}
    login = CIMultiDict({"Set-Cookie":"pt_key=intermediate; Domain=.m.jd.com; Path=/"})
    session = MockSession(_jd_response("pt_key=final; Domain=jd.com; Path=/", status=status))
    client = modules.providers.WebOrderClient(session, "jd", data)
    client._request_json = AsyncMock(return_value=({"islogin":1, "pin":"demo"},login))
    if status == 200:
        assert asyncio.run(client.async_validate()).credentials == {"cookie":"pt_pin=demo; pt_key=final"}
    else:
        with pytest.raises(modules.api.CainiaoError):
            asyncio.run(client.async_validate())
        assert client.credential_updates == data
    assert session.calls[0][1]["headers"]["Cookie"] == "pt_pin=demo; pt_key=intermediate"


def test_jd_mobile_rejects_different_account(modules):
    data = {"cookie":"pt_pin=demo; pt_key=initial"}
    session = MockSession()
    client = modules.providers.WebOrderClient(session, "jd", data)
    client._request_json = AsyncMock(return_value=({"islogin":1, "pin":"other"},{}))
    with pytest.raises(modules.api.CainiaoAuthError):
        asyncio.run(client.async_validate())
    assert not session.calls and client.credential_updates == data


@pytest.mark.parametrize("html", ["请先登录后查看订单", "请完成验证", "登录状态已失效"])
def test_jd_login_or_verification_page_cannot_commit_updates(modules, html):
    data = {"cookie":"pt_pin=demo; pt_key=initial"}
    session = MockSession(_jd_response("pt_key=wrong; Domain=jd.com; Path=/", html=html))
    client = modules.providers.WebOrderClient(session, "jd", data)
    client._request_json = AsyncMock(return_value=({"islogin":1},{}))
    with pytest.raises(modules.api.CainiaoAuthError):
        asyncio.run(client.async_validate())
    assert client.credential_updates == data


def test_windows_curl_escaping(modules):
    copied = 'curl ^"https://order.jd.com/center/list.action^" ^\r\n -b ^"pin=^%E4; thor=sample==^"'
    assert modules.web_login.import_session("jd", copied) == {"cookie":"pin=%E4; thor=sample=="}


def test_explicit_url_form_keeps_platform_origin_checks(modules):
    login = modules.web_login
    text = "curl --url 'https://order.jd.com/center/list.action' --cookie 'pin=test; thor=demo'"
    assert login.import_session("jd", text) == {"cookie":"pin=test; thor=demo"}
    for invalid in (text.replace("jd.com","jd.com.invalid"), text + " --url 'https://order.jd.com/'",
                    text + " 'https://invalid.example/'", text + "\ncurl 'https://order.jd.com/'"):
        with pytest.raises(login.SessionImportError):
            login.import_session("jd", invalid)


@pytest.mark.parametrize("list_value", ["listing", "detail"])
def test_jd_hk_detail_session_never_sent_to_preflight_and_survives_reload(modules, monkeypatch, list_value):
    p = modules.providers
    pair = {"cookie":"pin=test; thor=detail", "jd_hk_cookie":"thor=" + list_value, "jd_details_only":True}
    render = MagicMock(return_value={"state":"orders","rows":[{"codes":["DEMO123456"]}]})
    monkeypatch.setattr(p, "_render_orders", render)
    session = MockSession()
    client = p.WebOrderClient(session, "jd", pair)
    valid = asyncio.run(client.async_validate())
    assert valid.credentials == pair
    restored = p.WebOrderClient(session, "jd", valid.credentials)
    result = asyncio.run(restored.async_fetch_snapshot("example", detail_limit=2))
    assert not session.calls and result.jd_read_source=="hk_desktop" and result.partial
    assert render.call_count==2
    for call in render.call_args_list:
        assert call.args[1]["hk_list"]=={"thor":list_value}
        assert call.args[1]["cookies"]=={"pin":"test","thor":"detail"}
    with pytest.raises(p.SessionImportError):
        p.WebOrderClient(session, "jd", {**pair, "jd_hk_cookie":""})
    if list_value == "detail":
        with pytest.raises(p.SessionImportError):
            p.WebOrderClient(session, "jd", {**pair, "jd_details_only":False})


@pytest.mark.parametrize(("platform", "source", "expected"), [
    ("jd", "Request URL:\r\nhttps://order.jd.com/center/list.action\r\nCookie:\r\n"
     "pin=demo;\r\n  thor=sample==\r\nOther: discard", {"cookie": "pin=demo; thor=sample=="}),
    ("jd", "pin=demo;\nthor=sample==", {"cookie": "pin=demo; thor=sample=="}),
    ("jd", "curl 'https://order.jd.com/' --cookie='pin=demo; thor=sample=='",
     {"cookie": "pin=demo; thor=sample=="}),
    ("pdd", "请求网址：\nhttps://mobile.yangkeduo.com/orders.html\ncookie：\n"
     "pdd_user_id=99;\nPDDAccessToken=sample==\nAccept: text/html",
     {"access_token": "sample==", "cookie": "PDDAccessToken=sample==; pdd_user_id=99"}),
    ("pdd", "curl.exe https://mobile.yangkeduo.com/ --header=\"Cookie: PDDAccessToken=sample==\"",
     {"access_token": "sample==", "cookie": "PDDAccessToken=sample=="}),
])
def test_import_wrapped_browser_headers(modules, platform, source, expected):
    assert modules.web_login.import_session(platform, source) == expected


@pytest.mark.parametrize(("platform", "source", "code"), [
    ("jd", "curl 'https://order.jd.com/' -H 'Accept: text/html'", "web_no_cookie"),
    ("jd", "Cookie: other=example; pin=demo", "web_jd_incomplete"),
    ("pdd", "Cookie: pdd_user_id=12345", "web_pdd_incomplete"),
    ("jd", "Request URL:\nhttps://example.invalid/\nCookie: pin=demo; thor=sample", "web_wrong_site"),
    ("pdd", "curl https://order.jd.com/ -b 'PDDAccessToken=sample'", "web_wrong_site"),
    ("jd", "Cookie:\nAuthorization: example\npin=demo; thor=sample", "web_no_cookie"),
])
def test_import_errors_do_not_include_pasted_values(modules, platform, source, code):
    with pytest.raises(modules.api.CainiaoAuthError) as error:
        modules.web_login.import_session(platform, source)
    assert str(error.value) == code


def test_manual_cookie_supports_prefix_and_rejects_other_headers(modules):
    parse = modules.web_login.manual_cookie
    assert parse("Cookie:\r\nunb=demo;\r\n cookie2=sample==") == "unb=demo; cookie2=sample=="
    assert parse("Cookie：unb=demo; cookie2=sample==") == "unb=demo; cookie2=sample=="
    assert parse("sample==") == "sample=="
    for text in ("Cookie: unb=demo\nAuthorization: sample", "curl https://example.invalid -b 'a=b'"):
        with pytest.raises(modules.api.CainiaoAuthError):
            parse(text)


def test_translations_for_all_login_flows():
    from pathlib import Path
    base = Path(__file__).resolve().parents[1] / "custom_components" / "guotrace"
    for path in [base / "strings.json", *(base / "translations").glob("*.json")]:
        config = json.loads(path.read_text(encoding="utf-8"))["config"]
        assert {"taobao_qr", "xiaomi_qr", "web_login", "credentials", "reauth_confirm"} <= config["step"].keys()
        for step in ["credentials", "reauth_confirm"]:
            fields = config["step"][step]["data"]
            assert {"cookie", "use_experimental_qr", "use_web_login"} <= fields.keys()
            assert "cookie" in fields["cookie"].lower()
            assert any(w in fields["use_experimental_qr"].lower() for w in ("实验", "experimental"))
        assert config["error"]["cookie_required"]
        keys = ("web_missing_session", "web_wrong_site", "web_no_cookie",
                "web_jd_incomplete", "web_pdd_incomplete")
        assert len({config["error"][key] for key in keys}) == len(keys)
        assert {"invalid_phones", "web_missing_session", "xiaomi_service_failed", "xiaomi_parcel_failed"} <= config["error"].keys()
        qr_keys = ("qr_expired", "qr_status_failed", "qr_unavailable", "qr_canceled",
                   "taobao_qr_expired", "taobao_qr_timeout", "taobao_qr_waiting", "qr_not_confirmed")
        assert len({config["error"][key] for key in qr_keys}) == len(qr_keys)
        xiaomi_keys = ("xiaomi_missing_user", "xiaomi_missing_token", "xiaomi_missing_both", "xiaomi_parcel_4001",
                       "xiaomi_service_failed", "xiaomi_session_rejected", "xiaomi_parcel_failed")
        assert len({config["error"][key] for key in xiaomi_keys}) == len(xiaomi_keys)


def test_xiaomi_early_listener_lives_until_flow_removed(modules):
    async def run():
        boot = mi_responses()
        boot[1].payload["qr"] = "https://account.xiaomi.com/pass/qr/login?ticket=sample"
        image = MockResponse(b"\x89PNG\r\n\x1a\n")
        async def chunks(_):
            yield image.payload
        image.content = SimpleNamespace(iter_chunked=chunks)
        wait = asyncio.Event()
        started = asyncio.Event()
        poll = MockResponse({})
        async def delayed(_):
            started.set()
            await wait.wait()
            yield b'{"code":12345,"description":"verify"}'
        poll.content = SimpleNamespace(iter_chunked=delayed)
        session = MockSession(*boot, image, poll)
        login = modules.xiaomi_qr.XiaomiQrLogin(session)
        await login.async_start()
        assert started.is_set()
        task = login._waiter
        login.close()
        await asyncio.sleep(0)
        assert task.cancelled()
        assert len(session.calls) == 4
    asyncio.run(run())


def test_xiaomi_unknown_result_is_not_expiry(modules):
    async def run():
        login = modules.xiaomi_qr.XiaomiQrLogin(MockSession(*mi_responses(), MockResponse({"code":4321})))
        await login.async_start()
        with pytest.raises(modules.api.CainiaoResponseError):
            await login.async_check()
        login.close()
    asyncio.run(run())


def test_xiaomi_retry_generation_once(modules):
    async def run():
        session = MockSession(SocketTimeoutError(), *mi_responses(), MockResponse({"code":1,"desc":"expired"}))
        login = modules.xiaomi_qr.XiaomiQrLogin(session)
        assert (await login.async_start()).status == "NEW"
        assert (await login.async_check()).status == "EXPIRED"
        assert len(session.calls) == 4
        login.close()
    asyncio.run(run())


def test_pdd_zero_without_list_gets_orders_and_deduplicates(modules):
    client = modules.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=example; pdd_user_id=123"})
    client._call = AsyncMock(return_value={"success":True, "result":{"count":0}})
    order = {"trackingNumber":"TEST0000034", "orderStatusPrompt":"交易成功",
             "receiveTime":1783333333, "orderGoods":[{"goodsName":"商品","thumbUrl":"//images.example/item.jpg"}]}
    html = "<script>window.rawData = " + json.dumps(
        {"ordersStore":{"currentType":0,"uid":123,"orders":[order]}}
    ) + ";</script>"
    rows = client._order_rows(html, "123", 0)
    client._orders = AsyncMock(side_effect=[rows, [], rows])
    snap = asyncio.run(client.async_fetch_snapshot("test",detail_limit=0))
    assert snap.counts["completed"] == snap.counts["total"] == 1
    assert snap.parcels[0].title == "商品"
    assert snap.parcels[0].image_url == "https://images.example/item.jpg"
    assert not snap.partial
    with pytest.raises(modules.api.CainiaoAuthError):
        client._order_rows(html, "456", 0)
    with pytest.raises(modules.api.CainiaoResponseError):
        client._order_rows(html, "123", 3)
    client._call = AsyncMock(return_value={"success":True,"result":{"count":1}})
    with pytest.raises(modules.api.CainiaoResponseError):
        asyncio.run(client.async_validate())


def test_pdd_station_pickup_beats_completed_order(modules):
    client = modules.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=example; pdd_user_id=123"})
    station = {"combine_track_list":[{"tracking_number":"TEST123456789","pick_code":"1-2-3"}]}
    client._call = AsyncMock(return_value={"success":True, "result":{"combine_list":[station]}})
    client._orders = AsyncMock(return_value=[{"trackingNumber":"TEST123456789","receiveTime":1799999999,"orderStatusPrompt":"交易成功"}])
    snap = asyncio.run(client.async_fetch_snapshot("test",detail_limit=0))
    assert snap.counts["ready_for_pickup"] == 1
    assert snap.counts["completed"] == 0


def test_jd_order_is_not_a_waybill(modules):
    client = modules.providers.WebOrderClient(None, "jd", {"cookie":"pin=test; thor=sample"})
    rows = [{"title":"no waybill","status":"已完成","codes":[]},
            {"title":"parcel","status":"待收货","codes":["TEST1234567","TEST1234567"]}]
    result = client._rendered_snapshot({"state":"orders","rows":rows}, "jd")
    assert result.order_summary == {"visible":2,"completed":1,"without_tracking":1,"unresolved":0}
    assert result.counts["total"] == result.counts["in_transit"] == 1
    assert len(result.untracked_orders) == 1
    assert client._rendered_snapshot({"state":"loading"}, "jd") is None
    assert client._rendered_snapshot({"state":"empty"}, "jd").counts["total"] == 0
    rows[1]["codes"] = []
    assert client._rendered_snapshot({"state":"orders","rows":rows}, "jd").partial


@pytest.mark.parametrize("prompt", ["退款成功", "换货/补寄成功", "交易成功"])
def test_pdd_history_keeps_order_time_separate_from_shipment_events(modules, prompt):
    client = modules.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=example; pdd_user_id=123"})
    data = {"order_sn":"demo-order", "order_time":1797100000, "order_status_prompt":prompt}
    order = next(iter(client._index_orders([data], "demo").values()))
    shipment = next(iter(client._index_orders([{**data, "tracking_number":"TEST0000098"}], "demo").values()))
    info = shipment.as_dict()
    assert info["order_time"] == order["date"] and order["date"]
    assert not info["signed_time"] and not info["latest_time"]
    assert "demo-order" not in json.dumps(info)
    assert order["status"] == prompt


def test_pdd_paid_orders_without_waybills_are_shown_once_per_account(modules):
    def order(sn, prompt="拼单成功，待发货", **fields):
        return {"orderSn":sn, "trackingNumber":"", "orderStatusPrompt":prompt,
                "orderTime":1797100000, "shippingStatus":0, "shippingTime":0, "payStatus":2,
                "orderGoods":[{"goodsName":"示例商品", "thumbUrl":"//images.example/a.jpg"}],
                **fields}

    def fetch(uid, tabs):
        client = modules.providers.PinduoduoClient(
            None, {"cookie":f"PDDAccessToken=demo; pdd_user_id={uid}"}
        )
        client._call = AsyncMock(return_value={"success":True,"result":{"count":0}})
        client._orders = AsyncMock(side_effect=lambda tab: tabs.get(tab, []))
        client._detail = AsyncMock(return_value=[])
        result = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
        client._detail.assert_not_awaited()
        return result

    recent = [order("example-first"), order("cancelled","交易已取消"),
              order("unpaid","待付款"), order("refund","待发货，退款中"),
              order("notpaid",payStatus=1), order("sent",shippingTime=1797111111),
              order("", "待发货"), order("after","已完成"), order("bad",shippingStatus=2)]
    tab = [order("example-first"), order("example-new", "待发货",orderTime=1797200000000)]
    snap = fetch("1001",{0:recent,2:tab})
    assert snap.counts["total"] == 0
    assert snap.order_summary == {"without_tracking":2}
    newest, older = snap.untracked_orders
    assert newest["date"] > older["date"] and newest["title"] == "示例商品"
    assert newest["image_url"] == "https://images.example/a.jpg"
    assert newest["kind"] == "pending_shipment" and newest["source"] == "pdd"
    assert "example-first" not in str(older) and older["status"] == "拼单成功，待发货"
    other = fetch("1002",{0:[recent[0]]})
    assert other.untracked_orders[0]["order_key"] != older["order_key"]
    sent = order("example-first","待收货",trackingNumber="TEST88881111",shippingStatus=1)
    shipped = fetch("1001",{3:[sent],0:[sent],2:[recent[0]]})
    assert not shipped.untracked_orders and shipped.counts["total"] == 1
    assert shipped.parcels[0].order_key == older["order_key"]
    cancelled = fetch("1001",{0:[order("example-first","已取消")],2:[recent[0]]})
    assert not cancelled.untracked_orders


def test_jd_dynamic_shell_recovers_and_respects_login_check(modules, monkeypatch):
    def read():
        return asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))

    client = modules.providers.WebOrderClient(
        MockSession(*(MockResponse(b"<div id='app'/>", status=code)
                      for code in (200, 200, 200, 200, 429, 403))),
        "jd", {"cookie": "thor=example; pin=demo"},
    )
    results = iter([
        {"state": "orders", "rows": [{"title": "demo", "status": "已完成"}]},
        {"state": "empty"}, {"state": "login"}, {"state": "check"},
    ])
    monkeypatch.setattr(modules.providers, "_render_jd", lambda *_: next(results))
    assert read().order_summary["without_tracking"] == 1
    assert read().order_summary["visible"] == 0
    for error in (modules.api.CainiaoAuthError, modules.api.CainiaoVerificationRequired,
                  modules.api.CainiaoRateLimitError, modules.api.CainiaoVerificationRequired):
        with pytest.raises(error):
            read()


def test_pdd_station_explicit_fields_and_embedded_events(modules):
    client = modules.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=example; pdd_user_id=123"})
    station={"combineTrackList":[
        {"trackingNumber":"TEST1234561","pickup_code":"7-2-3","stationName":"测试驿站"},
        {"trackingNumber":"TEST1234562","pickCode":"***","statusDesc":"待取件"},
        {"trackingNumber":"TEST1234563","pickupCode":"TEST1234563","statusDesc":"已取件"},
    ]}
    client._call = AsyncMock(return_value={"success":True, "result":{"combineList":[station]}})
    client._orders = AsyncMock(return_value=[{
        "trackingNumber":"TEST1234564","orderStatusPrompt":"待收货","shippingTime":"1790000000",
        "track_list":[{"track_info":"已暂存于快递柜，请取件","time":"1790000010"}],
    }])
    snap=asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0))
    assert snap.counts["ready_for_pickup"]==3
    assert [p.pickup_code for p in snap.parcels]==["7-2-3","","",""]
    assert snap.parcels[0].pickup_station=="测试驿站"


def test_094_jd_cookie_priority_and_account_scope(modules):
    client = modules.providers.WebOrderClient(
        MockSession(_jd_response("thor=rotated; Domain=.jd.com; Path=/; Secure; HttpOnly; Priority=High")),
        "jd", {"cookie":"pin=demo; thor=initial"})
    asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0))
    assert client.credential_updates == {"cookie":"pin=demo; thor=rotated"}
    for line in ("thor=wrong; Domain=other.invalid; Path=/; Priority=High",
                 "thor=wrong; Domain=.jd.com; Path=/center; priority=low"):
        assert client._renewal(client._cookie, {"Set-Cookie":line})==client._cookie


def test_094_jd_pending_and_current_station_scan(modules):
    client = modules.providers.WebOrderClient(None,"jd",{"cookie":"pin=demo; thor=sample"})
    snap = client._rendered_snapshot({"state":"orders","rows":[
        {"status":"等待商家发货","title":"example","date":"2026-12-14"},
        {"status":"已完成","title":"closed","date":"2026-12-13"},
        {"status":"待收货","codes":["TEST12345678"],"traces":[
            {"time":"2026-12-14 09:00","text":"已揽收"},
            {"time":"2026-12-14 12:00","text":"已由驿站代收，取件码：7-9-1234"}]},
    ]},"sample")
    assert snap.counts["ready_for_pickup"]==1 and snap.parcels[0].pickup_code=="7-9-1234"
    assert snap.untracked_orders[0]["kind"]=="pending_shipment"
    assert "kind" not in snap.untracked_orders[1]


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [200, 424])
@pytest.mark.parametrize("code,error", [(40001, "CainiaoSessionExpired"), ("54001", "CainiaoVerificationRequired")])
async def test_pdd_station_login_rejection_stops_before_more_requests(modules, status, code, error):
    response = MockResponse({"error_code": code, "error_msg": "PRIVATE"}, status=status)
    request = MagicMock(return_value=response)
    client = modules.providers.PinduoduoClient(
        SimpleNamespace(request=request), {"cookie": "PDDAccessToken=demo; pdd_user_id=1"})
    client._orders = AsyncMock()
    with pytest.raises(getattr(modules.api, error)) as exc:
        await client.async_fetch_snapshot("demo", detail_limit=1)
    assert "PRIVATE" not in str(exc.value) and client.sync_stage == "list"
    client._orders.assert_not_awaited()
    request.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [b"not json", [], {"error_code": 123}, {"success": True, "error_code": 40001}])
async def test_pdd_station_unknown_424_keeps_order_fallback(modules, body):
    client = modules.providers.PinduoduoClient(
        SimpleNamespace(request=lambda *a, **kw: MockResponse(body, status=424)),
        {"cookie": "PDDAccessToken=demo; pdd_user_id=1"})
    client._orders = AsyncMock(return_value=[])
    with pytest.raises(modules.providers.StationServiceUnavailable):
        await client.async_fetch_snapshot("demo", detail_limit=0)
    assert client._orders.await_count == 3


@pytest.mark.asyncio
async def test_pdd_separate_order_session_preserved_without_retrying_expired_station(modules):
    request = MagicMock(return_value=MockResponse({"error_code": "40001"}, status=424))
    client = modules.providers.PinduoduoClient(SimpleNamespace(request=request),
        {"cookie": "PDDAccessToken=orders; pdd_user_id=1", "access_token": "pickup"})
    client._orders = AsyncMock(side_effect=lambda tab: [] if tab else [
        {"trackingNumber": "DEMO12345888", "orderSn": "demo-22",
         "orderStatusPrompt": "待收货", "shippingTime": "1700000000"}])
    for _ in range(2):
        data = await client.async_fetch_snapshot("demo", detail_limit=1)
        assert data.partial and "驿站登录已失效" in data.warning
        assert [p.tracking_number for p in data.parcels] == ["DEMO12345888"]
    client._orders = AsyncMock(return_value=[])
    with pytest.raises(modules.api.CainiaoSessionExpired):
        await client.async_fetch_snapshot("demo", detail_limit=0)
    request.assert_called_once()


def test_pdd_station_dependency_rejects_false_empty_and_auth_bypass(modules):
    pdd = modules.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=demo; pdd_user_id=1"})
    pdd._session = SimpleNamespace(request=lambda *a, **k:MockResponse({},status=424))
    pdd._orders = AsyncMock(return_value=[{"trackingNumber":"DEMO12345888", "orderSn":"demo-22",
                                            "orderStatusPrompt":"待收货", "shippingTime":"1700000000"}])
    snap=asyncio.run(pdd.async_fetch_snapshot("example",detail_limit=0))
    assert len(snap.parcels)==1 and snap.partial and "424" in snap.warning
    pdd._orders = AsyncMock(return_value=[])
    with pytest.raises(modules.providers.StationServiceUnavailable):
        asyncio.run(pdd.async_fetch_snapshot("example",detail_limit=0))
    for status,err in ((403, modules.api.CainiaoAuthError), (429, modules.api.CainiaoRateLimitError)):
        pdd._session = SimpleNamespace(request=lambda *a, **k:MockResponse({},status=status))
        pdd._orders.reset_mock()
        with pytest.raises(err):
            asyncio.run(pdd.async_fetch_snapshot("example",detail_limit=0))
        pdd._orders.assert_not_awaited()


def test_pdd_active_order_survives_station_and_recent_tab_outage(modules):
    pdd = modules.providers.PinduoduoClient(None, {"cookie": "PDDAccessToken=demo; pdd_user_id=1"})
    pdd._session = SimpleNamespace(request=lambda *a, **k: MockResponse({}, status=424))
    pdd._orders = AsyncMock(side_effect=[
        [{"trackingNumber": "DEMO12345888", "orderSn": "demo-22",
          "orderStatusPrompt": "待收货", "shippingTime": "1700000000"}],
        [], modules.api.CainiaoConnectionError("temporary"),
    ])
    data = asyncio.run(pdd.async_fetch_snapshot("example", detail_limit=0))
    assert data.partial and "424" in data.warning
    assert [p.tracking_number for p in data.parcels] == ["DEMO12345888"]


def test_jd_import_respects_verified_order_page_with_both_sessions(modules):
    load = modules.web_login.import_session
    data = "pin=demo; thor=desktop; other=keep; pt_key=mobile; pt_pin=demo"
    desktop = {"cookie": "pin=demo; thor=desktop; other=keep"}
    assert load("jd", "curl 'https://order.jd.com/center/list.action' -b '" + data + "'") == desktop
    assert load("jd", "请求网址：https://order.jd.com/center/list.action\nCookie: " + data) == desktop
    mobile = {"cookie": "pt_key=mobile; pt_pin=demo"}
    assert load("jd", "Request URL: https://trade.m.jd.com/order/\nCookie: " + data) == mobile
    assert load("jd", data) == mobile
    with pytest.raises(modules.web_login.SessionImportError, match="web_mixed_accounts"):
        load("jd", "Request URL: https://order.jd.com/\nCookie: " + data.replace("pt_pin=demo", "pt_pin=other"))


def shipment_page_client(modules):
    client = modules.providers.PinduoduoClient(
        None, {"cookie": "PDDAccessToken=demo; pdd_user_id=12; other=private"}
    )
    row = {"orderSn": "100000-200000", "trackingNumber": "TEST12345678", "shippingTime": "1700000000",
           "orderStatusPrompt": "待收货", "extraInfo": {"message": "请凭取件码领取"}}
    store = {"orderSn": row["orderSn"], "uid": "12",
             "traceData": {"shipping": {"trackingNumber": row["trackingNumber"], "traces": [
                 {"info": "快件已揽收", "time": "2026-01-01 08:00:00"},
                 {"info": "快件已到驿站，请凭取件码领取", "time": "2026-01-02 11:00:00"}]}},
             "cabinetData": {"status": 3, "code": "A-22-123", "companyName": "示例驿站", "address": "PRIVATE"}}
    client._station_groups = AsyncMock(return_value=[])
    client._orders = AsyncMock(side_effect=lambda tab: [row] if tab == 3 else [])
    return client, row, store


def shipment_html(store):
    return "window.rawData = " + json.dumps({"store": store}, ensure_ascii=False) + "; extra();"


def test_pdd_own_cabinet_ticket_and_timeline(modules):
    client, row, store = shipment_page_client(modules)
    client._session = SimpleNamespace(get=MagicMock(return_value=MockResponse(shipment_html(store).encode())))
    client._call = AsyncMock()
    snap = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
    p = snap.parcels[0]
    assert snap.counts["ready_for_pickup"] == 1 and p.pickup_code == "A-22-123"
    assert p.pickup_station == "示例驿站" and len(p.timeline) == 2 and not p.timeline_source
    assert p.as_dict()["pickup_code"] == p.pickup_code and not p.as_dict(include_sensitive=False)["pickup_code"]
    assert row["orderSn"] not in str(p.as_dict()) and "PRIVATE" not in str(p.as_dict())
    client._call.assert_not_awaited()
    args, kw = client._session.get.call_args
    assert args == ("https://mobile.yangkeduo.com/goods_express.html",)
    assert kw["params"] == {"order_sn": row["orderSn"], "tracking_number": row["trackingNumber"]}
    assert kw["allow_redirects"] is False and "private" not in str(kw["headers"])


@pytest.mark.parametrize("case", ["wrong_account", "wrong_order", "wrong_waybill", "no_waybill", "cabinet_mismatch",
                                   "missing_time", "older", "bad_json", "picked", "delivered", "transit", "hidden",
                                   "inactive", "sms", "masked", "phone", "tracking", "previously_withheld"])
def test_pdd_cabinet_ticket_requires_current_authorized_shipment(modules, case):
    client, row, store = shipment_page_client(modules)
    ref = modules.providers._OrderLookup.from_row(row)
    p = []
    client._merge_orders(p, [row], "test")
    parcel = p[0]
    shipping, cabinet = store["traceData"]["shipping"], store["cabinetData"]
    if case == "wrong_account":
        store["uid"] = "other"
    elif case == "wrong_order":
        store["orderSn"] = "000000-111111"
    elif case == "wrong_waybill":
        shipping["trackingNumber"] = "OTHER123456"
    elif case == "no_waybill":
        shipping.pop("trackingNumber")
    elif case == "cabinet_mismatch":
        cabinet["mailNo"] = "OTHER123456"
    elif case == "missing_time":
        for event in shipping["traces"]:
            event["time"] = ""
    elif case == "older":
        parcel.latest_time = "2026-02-01 10:00:00"
    elif case in ("picked", "delivered", "transit"):
        shipping["traces"].append({"time": "2026-01-03 15:00:00",
            "info": {"picked":"您已取件", "delivered":"本人已签收", "transit":"已发往下一站"}[case]})
    elif case == "hidden":
        cabinet["showPickupCode"] = False
    elif case == "inactive":
        cabinet["status"] = 0
    elif case == "previously_withheld":
        parcel.pickup_withheld = True
    elif case != "bad_json":
        cabinet["code"] = {"sms":"NEED_SMS", "masked":"B-1-****", "phone":"0"*11,
                           "tracking":row["trackingNumber"]}[case]
    html = "window.rawData = {oops" if case == "bad_json" else shipment_html(store)
    out = client._parse_order_shipment(html, parcel, ref)
    assert not out or not out.as_dict()["pickup_code"]
    if case in ("picked", "delivered"):
        assert out.canonical_status.value in ("delivered", "picked_up")
    assert not parcel.pickup_code


@pytest.mark.parametrize("case", ["split", "switched", "completed", "disabled", "history", "conflict"])
def test_pdd_no_order_page_for_ambiguous_or_unrequested_shipments(modules, case):
    client,row,_ = shipment_page_client(modules)
    rows = [row]
    if case=="split":
        rows.append({**row, "trackingNumber":"OTHER123456"})
    if case=="conflict":
        rows.append({**row, "orderSn":"200000-100000"})
    if case=="completed":
        row.update(orderStatusPrompt="已签收", receiveTime="1700001234")
    client._orders = AsyncMock(side_effect=lambda tab: rows if tab==(0 if case=="history" else 3) else [])
    client._session = MagicMock()
    client._detail = AsyncMock(return_value=[])
    snap = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=0 if case in ("disabled","switched") else 2))
    if case=="switched":
        snap.parcels[0].account_id = "not-this-buyer"
        assert asyncio.run(client.async_order_shipment(snap.parcels[0])) is None
    client._session.get.assert_not_called()


@pytest.mark.parametrize("status", [403, 429, 302])
def test_pdd_page_never_follows_redirects_and_stops_on_challenge(modules,status):
    client,_,_=shipment_page_client(modules)
    client._session = SimpleNamespace(get=MagicMock(return_value=MockResponse({},status=status)))
    client._call = AsyncMock(return_value={})
    client._detail = AsyncMock(return_value=[])
    snap = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    assert len(snap.parcels)==1 and not snap.parcels[0].pickup_code
    assert client._session.get.call_args.kwargs["allow_redirects"] is False
    if status in (403,429):
        assert snap.partial
        client._detail.assert_not_awaited()
    else:
        client._detail.assert_awaited_once()


@pytest.mark.parametrize("case", ["cabinet", "assistant", "mismatch", "other_user", "expired", "unclear",
                                  "inactive", "sms", "redirect", "bad_json", "challenge", "masked", "conflict"])
def test_pdd_own_account_ticket_fallback(modules, case):
    client, row, store = shipment_page_client(modules)
    cabinet = store.pop("cabinetData")
    if case == "inactive":
        store["cabinetData"] = {**cabinet, "status": 0}
    if case == "sms":
        store["cabinetData"] = {**cabinet, "code": "NEED_SMS"}
    detail = {"success": True, "result": cabinet if case == "cabinet" else {}}
    reply = MockResponse(b"invalid" if case == "bad_json" else detail,
                         status={"challenge": 403, "redirect": 302}.get(case, 200))

    async def chunks(size):
        yield await reply.read()

    reply.content.iter_chunked = chunks
    client._session = SimpleNamespace(get=MagicMock(side_effect=[MockResponse(shipment_html(store).encode()), reply]))
    result = dict(order_sn=row["orderSn"], tracking_number=row["trackingNumber"],
                  status_type=400, pick_code="取件码：B-1-345")
    records = [None, {"tracking_number": "NOTOURS123"}, result]
    if case == "mismatch":
        result["order_sn"] = "111111-111111"
    elif case == "other_user":
        result["uid"] = 13
    elif case == "expired":
        result["status_type"] = 500
    elif case == "unclear":
        result.pop("order_sn")
    elif case == "masked":
        result["pick_code"] = "B-1-***"
    elif case == "conflict":
        records.append({**result, "pick_code": "C-2-111"})
    client._call = AsyncMock(return_value={"success": True, "result": {"track_info_list": records}})
    snap = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
    assert len(snap.parcels) == 1
    p = snap.parcels[0]
    if case in ("sms", "inactive", "challenge", "cabinet"):
        client._call.assert_not_awaited()
    else:
        client._call.assert_awaited_once()
    if case == "cabinet":
        assert p.pickup_code == "A-22-123" and p.pickup_source == "pdd_cabinet"
        assert client._session.get.call_args.kwargs["allow_redirects"] is False
    elif case in ("assistant", "bad_json", "redirect"):
        assert p.pickup_code == "B-1-345" and p.pickup_source == "pdd_assistant"
        assert "pickup_source" not in p.as_dict(include_sensitive=False)
    else:
        assert not p.pickup_code
    if case != "challenge":
        assert len(p.timeline) == 2 and snap.counts["ready_for_pickup"] == 1


def test_jd_uses_only_verified_same_account_alternate_once(modules, monkeypatch):
    desktop = "pin=sample; thor=pc"
    mobile = "pt_pin=sample; pt_key=mobile"
    test = modules.providers.WebOrderClient
    for other in ("pt_pin=other; pt_key=other", "pin=sample; thor=pc2", "pt_pin=sample"):
        with pytest.raises(modules.api.CainiaoAuthError):
            test(None, "jd", {"cookie": desktop, "jd_backup_cookie": other})
    session = MockSession(_jd_response(status=401), _jd_response(), _jd_response())
    login = AsyncMock(return_value=({"islogin":1, "pin":"sample"}, {}))
    monkeypatch.setattr(test, "_request_json", login)
    client = test(session, "jd", {"cookie": desktop, "jd_backup_cookie": mobile})
    result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
    assert result.parcels and client._mobile
    assert client.credential_updates == {"cookie": mobile, "jd_backup_cookie": ""}
    assert [args[1]["headers"]["Cookie"] for args in session.calls] == [desktop, mobile]
    restored = test(session, "jd", client.credential_updates)
    asyncio.run(restored.async_fetch_snapshot("demo", detail_limit=1))
    assert session.calls[-1][1]["headers"]["Cookie"] == mobile
    assert login.await_count == 2 and not restored._backup


@pytest.mark.parametrize("case", ["verify", "limited", "security_page", "different", "logout", "empty", "both_expired"])
def test_jd_never_promotes_on_unverified_data(modules, monkeypatch, case):
    test = modules.providers.WebOrderClient
    desktop, mobile = "pin=sample; thor=pc", "pt_pin=sample; pt_key=mobile"
    main = {
        "verify": _jd_response(status=403), "limited": _jd_response(status=429),
        "security_page": _jd_response(html="请完成验证"),
        "different": _jd_response("pin=other; Domain=jd.com; Path=/"),
        "logout": _jd_response("thor=deleted; Domain=jd.com; Path=/; Max-Age=0"),
    }
    session = MockSession(main.get(case,_jd_response(status=401)), _jd_response(html="我的订单"))
    login = AsyncMock(return_value=({"islogin":int(case!="both_expired"), "pin":"sample"}, {}))
    monkeypatch.setattr(test, "_request_json", login)
    client = test(session, "jd", {"cookie": desktop, "jd_backup_cookie": mobile})
    with pytest.raises(modules.api.CainiaoError):
        asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))
    assert client.credential_updates == {"cookie": desktop} and client._backup == mobile
    assert login.await_count == int(case not in main)


def test_jd_validate_both_logins_and_reverse_direction(modules, monkeypatch):
    test = modules.providers.WebOrderClient
    desktop, mobile = "pin=sample; thor=pc", "pt_pin=sample; pt_key=mobile"
    data = {"cookie":mobile, "jd_backup_cookie":desktop}
    login = AsyncMock(side_effect=[({"islogin":1,"pin":"sample"}, {}), ({"islogin":0}, {})])
    monkeypatch.setattr(test, "_request_json", login)
    session = MockSession(_jd_response(), _jd_response(), _jd_response())
    client = test(session, "jd", data)
    assert asyncio.run(client.async_validate()).credentials == data
    assert [v[1]["headers"]["Cookie"] for v in session.calls] == [mobile,desktop]
    assert asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0)).parcels
    assert client.credential_updates == {"cookie":desktop, "jd_backup_cookie":""}


@pytest.mark.parametrize("state,reason", [("unsupported","renderer_unavailable"),
                                          ("loading","page_unreadable"), ("mobile","mobile_no_waybill")])
def test_jd_explains_unknown_without_guessing_zero(modules, monkeypatch, state,reason):
    session = MockSession(_jd_response(html="我的订单"))
    cookie = "pt_pin=test; pt_key=demo" if state=="mobile" else "pin=test; thor=demo"
    client = modules.providers.WebOrderClient(session, "jd", {"cookie":cookie})
    client._request_json = AsyncMock(return_value=({"islogin":1,"pin":"test"},{}))
    monkeypatch.setattr(modules.providers, "_render_jd", lambda *args:{"state":state})
    result = asyncio.run(client.async_fetch_snapshot("test",detail_limit=0))
    assert result.partial and result.jd_order_state == reason
    assert "未知" in result.warning and "demo" not in result.warning


@pytest.mark.parametrize("location", ["https://order.jd.hk/orders?ref=hidden", "//ORDER.JD.HK/list"])
@pytest.mark.parametrize("validating", [True, False])
def test_jd_international_redirect_stays_on_original_site(modules, monkeypatch, location, validating):
    p = modules.providers
    response = _jd_response("thor=unexpected; Domain=jd.com; Path=/", status=302)
    response.headers["Location"] = location
    session = MockSession(response)
    desktop, mobile = "pin=sample; thor=pc", "pt_pin=sample; pt_key=mobile"
    client = p.WebOrderClient(session, "jd", {"cookie": desktop, "jd_backup_cookie": mobile})
    render = MagicMock(side_effect=AssertionError("should not render a redirect"))
    monkeypatch.setattr(p, "_render_jd", render)
    if validating:
        with pytest.raises(modules.api.CainiaoError) as error:
            asyncio.run(client.async_validate())
        assert not isinstance(error.value, modules.api.CainiaoAuthError)
        message = str(error.value)
    else:
        result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))
        assert result.partial and not result.parcels and result.jd_order_state == "international_redirect"
        message = result.warning
    assert "国际站" in message and "hidden" not in message and "thor" not in message
    assert client.credential_updates == {"cookie": desktop} and client._backup == mobile
    assert len(session.calls) == 1 and session.calls[0][1]["allow_redirects"] is False
    render.assert_not_called()


@pytest.mark.parametrize("location", [
    "https://order.jd.hk.example.com/", "https://order.jd.hk@example.com/",
    "https://example.com/?next=order.jd.hk", "https://passport.jd.com/verify",
    "https://other@order.jd.hk/", "https://order.jd.hk:8080/", "",
])
def test_jd_unrecognized_redirect_still_stops(modules, location):
    response = _jd_response(status=302)
    response.headers["Location"] = location
    session = MockSession(response)
    client = modules.providers.WebOrderClient(session, "jd", {"cookie": "pin=demo; thor=test"})
    with pytest.raises(modules.api.CainiaoVerificationRequired):
        asyncio.run(client.async_validate())
    assert len(session.calls) == 1


def _jd_redirect(path="/center/list.action"):
    response = _jd_response(status=302)
    response.headers["Location"] = "https://order.jd.hk" + path
    return response


@pytest.mark.parametrize("validating", [False, True])
def test_jd_read_standby_when_order_page_changes_region(modules, monkeypatch, validating):
    p = modules.providers
    desktop = "pin=sample; thor=pc"
    mobile = "pt_pin=sample; pt_key=mobile"
    orders = _jd_response("pt_key=fresh; Path=/; Domain=jd.com", html="""
        <script type="application/json">{"orders":[{"waybillNo":"JD13579135",
        "productName":"example","statusDesc":"派送中","companyName":"京东物流"}]}</script>""")
    session = MockSession(_jd_redirect("/center/list.action?ignore=private"), orders)
    client = p.WebOrderClient(session, "jd", {"cookie": desktop, "jd_backup_cookie": mobile})
    login = AsyncMock(return_value=({"islogin": 1, "pin":"sample"}, {}))
    monkeypatch.setattr(p.WebOrderClient, "_request_json", login)
    if validating:
        data = asyncio.run(client.async_validate()).credentials
    else:
        result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=2))
        assert [x.tracking_number for x in result.parcels] == ["JD13579135"]
        assert result.parcels[0].carrier == "京东物流"
        assert result.parcels[0].title == "example"
        assert result.jd_read_source == "mobile_backup"
        data = client.credential_updates
    assert data["cookie"] == desktop and "fresh" in data["jd_backup_cookie"]
    assert login.await_count == 1
    assert [url for url, _ in session.calls] == ["https://order.jd.com/center/list.action",
                                                "https://trade.m.jd.com/order/orderlist_jdm.shtml"]
    assert [opts["headers"]["Cookie"] for _, opts in session.calls] == [desktop, mobile]
    assert all(not opts["allow_redirects"] for _, opts in session.calls)


@pytest.mark.parametrize("host", ["order.jd.hk", "o.jd.hk"])
def test_jd_only_accepts_domestic_sessions(modules, host):
    with pytest.raises(modules.web_login.SessionImportError):
        modules.web_login.import_session("jd", f"curl 'https://{host}/' -b 'pin=sample; thor=hk'")


def test_jd_mobile_renders_authorized_orders_if_html_shell(modules, monkeypatch):
    p = modules.providers
    client = p.WebOrderClient(MockSession(_jd_response(html="<title>订单</title>")), "jd",
                              {"cookie":"pt_pin=sample; pt_key=h5"})
    client._request_json = AsyncMock(return_value=({"islogin":1, "pin":"sample"}, {}))
    render = MagicMock(return_value={"state":"orders","rows":[{
        "status":"待收货", "codes":["JD13579135"], "title":"sample", "carrier":"京东物流",
        "traces":[{"text":"快件派送中", "time":"2026-12-16 11:50:00"}]}]})
    monkeypatch.setattr(p, "_render_orders", render)
    result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=2))
    assert result.parcels[0].tracking_number == "JD13579135"
    assert result.parcels[0].timeline[0].text == "快件派送中"
    assert render.call_args.args[1]["site"] == "mobile"


@pytest.mark.parametrize("state", ["empty","orders","incomplete","check","limited"])
def test_jd_standby_respects_evidence_and_stop_conditions(modules, monkeypatch, state):
    p = modules.providers
    desktop, mobile = "pin=sample; thor=pc", "pt_pin=sample; pt_key=phone"
    session = MockSession(_jd_redirect("/"), _jd_response(html="<title>订单</title>"))
    client = p.WebOrderClient(session, "jd", {"cookie":desktop, "jd_backup_cookie":mobile})
    login = AsyncMock(return_value=({"islogin":1,"pin":"sample"},{}))
    monkeypatch.setattr(p.WebOrderClient, "_request_json", login)
    rendered = {"state":state, "rows":[{"title":"sample","status":"待收货","codes":[]}] if state=="orders" else []}
    monkeypatch.setattr(p, "_render_orders", lambda *_: rendered)
    if state in ("check","limited"):
        with pytest.raises(modules.api.CainiaoVerificationRequired if state=="check" else modules.api.CainiaoRateLimitError):
            asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    else:
        result = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
        if state=="empty":
            assert not result.partial and result.jd_order_state=="empty" and result.jd_read_source=="mobile_backup"
        else:
            assert result.partial and result.jd_order_state=="international_redirect"
    assert client.credential_updates == {"cookie": desktop} and client._backup==mobile
    assert len(session.calls)==2 and login.await_count==1


def test_jd_mobile_redirect_reads_only_domestic_desktop(modules, monkeypatch):
    p = modules.providers
    response = _jd_redirect()
    response.headers["Location"] = "https://o.jd.hk/"
    session = MockSession(response, _jd_response())
    client = p.WebOrderClient(session,"jd", {"cookie":"pt_pin=demo; pt_key=phone",
                                            "jd_backup_cookie":"pin=demo; thor=pc"})
    client._request_json = AsyncMock(return_value=({"islogin":1,"pin":"demo"},{}))
    result = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=2))
    assert result.jd_read_source=="desktop_backup" and result.parcels[0].tracking_number=="SAMPLE123456"
    assert [url for url,_ in session.calls]==["https://trade.m.jd.com/order/orderlist_jdm.shtml",
                                            "https://order.jd.com/center/list.action"]
    assert client._mobile and not client.switched


@pytest.mark.parametrize("html", ["我的订单 订单号：812345678934", "我的订单 运单号：JD12345678****"])
def test_jd_no_fabricated_tracking_from_ids_or_masked_labels(modules, monkeypatch, html):
    p = modules.providers
    client = p.WebOrderClient(MockSession(_jd_response(html=html)), "jd", {"cookie":"pin=sample; thor=pc"})
    monkeypatch.setattr(p, "_render_orders", lambda *_: {"state":"incomplete"})
    result = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    assert result.partial and not result.parcels and result.jd_order_state=="list_incomplete"


def test_jd_redirect_without_domestic_alternate_makes_no_second_request(modules,monkeypatch):
    p = modules.providers
    session = MockSession(_jd_redirect())
    client = p.WebOrderClient(session,"jd",{"cookie":"pin=demo; thor=pc"})
    monkeypatch.setattr(p,"_render_orders", MagicMock(side_effect=AssertionError("unexpected render")))
    result = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    assert result.partial and result.jd_order_state=="international_redirect"
    assert len(session.calls)==1 and session.calls[0][1]["allow_redirects"] is False


def test_jd_region_never_falls_back_on_verification(modules,monkeypatch):
    p = modules.providers
    session = MockSession(_jd_redirect("/?challenge=1"))
    client = p.WebOrderClient(session, "jd", {"cookie":"pin=demo; thor=pc","jd_backup_cookie":"pt_pin=demo; pt_key=phone"})
    login = AsyncMock()
    monkeypatch.setattr(p.WebOrderClient,"_request_json",login)
    with pytest.raises(modules.api.CainiaoVerificationRequired):
        asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    assert len(session.calls)==1
    login.assert_not_awaited()


@pytest.mark.parametrize("state", ["login", "unavailable", "incomplete", "unsupported"])
def test_jd_authenticated_mobile_without_orders_uses_same_account_desktop_once(modules, monkeypatch, state):
    p = modules.providers
    session = MockSession(_jd_response("pt_key=fresh; Path=/; Domain=jd.com", html="我的订单"), _jd_response())
    client = p.WebOrderClient(session, "jd", {"cookie": "pt_pin=demo; pt_key=phone",
                                              "jd_backup_cookie": "pin=demo; thor=pc"})
    client._request_json = AsyncMock(return_value=({"islogin": 1, "pin": "demo"}, {}))
    render = MagicMock(return_value={"state": state})
    monkeypatch.setattr(p, "_render_jd", render)
    result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=2))
    assert result.jd_read_source == "desktop_backup"
    assert [row.tracking_number for row in result.parcels] == ["SAMPLE123456"]
    assert client.site == "mobile" and not client.switched
    assert "pt_key=fresh" in client.credential_updates["cookie"]
    assert len(session.calls) == 2 and "pt_key" not in session.calls[1][1]["headers"]["Cookie"]
    render.assert_called_once()


@pytest.mark.parametrize("state", ["check", "limited", "empty", "orders"])
def test_jd_mobile_read_stops_before_backup_on_challenge_limit_or_known_result(modules, monkeypatch, state):
    p = modules.providers
    session = MockSession(_jd_response(html="我的订单"))
    client = p.WebOrderClient(session, "jd", {"cookie": "pt_pin=demo; pt_key=phone",
                                              "jd_backup_cookie": "pin=demo; thor=pc"})
    client._request_json = AsyncMock(return_value=({"islogin": 1, "pin": "demo"}, {}))
    rows = [{"status": "待发货", "title": "sample"}] if state == "orders" else []
    monkeypatch.setattr(p, "_render_jd", lambda *args: {"state": state, "rows": rows})
    if state in ("check", "limited"):
        error = modules.api.CainiaoVerificationRequired if state == "check" else modules.api.CainiaoRateLimitError
        with pytest.raises(error):
            asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
    else:
        result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
        assert result.jd_order_state == state
    assert len(session.calls) == 1


def test_jd_structured_shipping_metadata_is_waybill_scoped(modules):
    client = modules.providers.WebOrderClient(None, "jd", {"cookie": "pin=demo; thor=pc"})
    row = {"waybillNo": "WAYBILL000091", "senderCity": "杭州市", "receiverCity": "武汉市",
           "estimatedDeliveryDesc": "预计明天送达", "nextStationEta": "预计今天到达",
           "orderTime": "2026-12-14 14:00:00", "companyName": "京东物流", "goodsName": "样品"}
    row["tracePointVOList"] = [
        {"carriageId":"WAYBILL000092","msgTime":"2026-12-16 09:00:00","message":"其他快递"},
        {"carriageId":"WAYBILL000091","msgTime":"2026-12-15 09:00:00","message":"运输中","cityName":"杭州"},
        {"message":"缺少时间"},
    ]
    result, = client._walk_rows([row], "test")
    assert [(e.text, e.location) for e in result.timeline] == [("运输中", "杭州")]
    assert result.origin_city.startswith("杭州") and result.destination_city.startswith("武汉")
    assert "明天" in result.estimated_delivery and "今天" in result.next_station_eta
    assert result.order_time == row["orderTime"] and result.carrier == "京东物流"
    split = {**row, "status":"已发货","codes":["WAYBILL000091","WAYBILL000092"]}
    both = client._rendered_snapshot({"state":"orders","rows":[split]}, "test")
    assert len(both.parcels) == 2 and all(not p.estimated_delivery and not p.timeline for p in both.parcels)


def test_jd_hk_desktop_requires_explicit_pair_and_verified_waybill(modules, monkeypatch):
    p = modules.providers
    sessions = {"cookie":"pin=example; thor=domestic", "jd_hk_cookie":"thor=listOnly"}
    site = MockSession(_jd_redirect("/center/list.action?ignored=1"), _jd_redirect())
    client = p.WebOrderClient(site, "jd", sessions)
    render = MagicMock(return_value={"state": "orders", "rows": [{
        "codes":["TESTPKG987654"], "carrier":"申通快递", "title":"示例",
        "traces":[{"time":"2026-12-16 11:23:00","text":"已签收 本人签收"},
                  {"time":"2026-12-16 09:05:00","text":"快件正在派送"}],
    }]})
    monkeypatch.setattr(p, "_render_orders", render)
    valid = asyncio.run(client.async_validate())
    assert valid.credentials == sessions and valid.account_id == p.web_account_id("jd", sessions)
    snapshot = asyncio.run(client.async_fetch_snapshot("example", detail_limit=20))
    assert snapshot.partial and snapshot.jd_read_source == "hk_desktop"
    assert snapshot.parcels[0].signed_time == "2026-12-16 11:23:00"
    assert len(snapshot.parcels[0].timeline) == 2
    assert len(site.calls) == 2
    assert all(opts["headers"]["Cookie"] == sessions["cookie"] and not opts["allow_redirects"]
               for _,opts in site.calls)
    for call in render.call_args_list:
        assert call.args == ("jd", {"cookies":{"pin":"example","thor":"domestic"},
                                    "hk_list":{"thor":"listOnly"}, "limit":3,"site":"hk_desktop"})
    assert "listOnly" not in str(snapshot)


@pytest.mark.parametrize("state", ["check", "limited", "login", "unsupported", "incomplete", "orders", "empty"])
def test_jd_hk_never_confirms_empty_or_blocked_page(modules, monkeypatch, state):
    p = modules.providers
    client = p.WebOrderClient(MockSession(_jd_redirect(), _jd_redirect()), "jd",
                              {"cookie":"pin=example; thor=domestic", "jd_hk_cookie":"thor=listOnly"})
    render = MagicMock(return_value={"state":state,"rows":[{"title":"empty","codes":[]}]})
    monkeypatch.setattr(p, "_render_orders", render)
    exc = {"check":p.CainiaoVerificationRequired,"limited":p.CainiaoRateLimitError,
           "login":p.CainiaoAuthError}.get(state, p.SessionImportError)
    with pytest.raises(exc):
        asyncio.run(client.async_validate())
    if exc == p.SessionImportError:
        failed = asyncio.run(client.async_fetch_snapshot("example", detail_limit=2))
        assert failed.partial and not failed.order_summary and not failed.parcels
        assert failed.jd_order_state in ("renderer_unavailable","hk_incomplete")


@pytest.mark.parametrize("stage", ["list", "detail"])
@pytest.mark.parametrize("validate", [True, False])
def test_jd_hk_distinguishes_stable_login_pages(modules, monkeypatch, stage, validate):
    p = modules.providers
    client = p.WebOrderClient(MockSession(_jd_redirect()), "jd",
                              {"cookie":"pin=example; thor=domestic", "jd_hk_cookie":"thor=listOnly"})
    render = MagicMock(return_value={"state":"login","stage":stage})
    monkeypatch.setattr(p, "_render_orders", render)
    with pytest.raises(p.JdPageLoginRequired) as error:
        asyncio.run(client.async_validate() if validate else client.async_fetch_snapshot("example", detail_limit=1))
    assert error.value.reason == f"hk_{stage}_login"
    assert "listOnly" not in str(error.value) and "domestic" not in str(error.value)
    render.assert_called_once()


@pytest.mark.parametrize("target", ["https://o.jd.hk/list", "https://order.jd.hk/other",
                                   "https://order.jd.hk/center/list.action?verify=true",
                                   "https://order.jd.hk.attacker.invalid/center/list.action"])
def test_jd_hk_never_activates_on_other_redirects(modules, monkeypatch, target):
    p = modules.providers
    resp = _jd_redirect()
    resp.headers["Location"] = target
    client = p.WebOrderClient(MockSession(resp), "jd",
                              {"cookie":"pin=example; thor=domestic", "jd_hk_cookie":"thor=listOnly"})
    render = MagicMock()
    monkeypatch.setattr(p, "_render_orders", render)
    with pytest.raises((p.JdInternationalRedirect, p.CainiaoVerificationRequired)):
        asyncio.run(client.async_validate())
    render.assert_not_called()


@pytest.mark.parametrize("reason", ["detail_redirect", "no_waybill"])
def test_jd_hk_incomplete_details_cannot_clear_or_accept_account(modules, monkeypatch, reason):
    p = modules.providers
    client = p.WebOrderClient(MockSession(), "jd", {
        "cookie":"pin=example; thor=domestic", "jd_hk_cookie":"thor=listOnly", "jd_details_only":True,
    })
    monkeypatch.setattr(p, "_render_orders", MagicMock(return_value={"state":reason}))
    with pytest.raises(p.SessionImportError) as failed:
        asyncio.run(client.async_validate())
    assert failed.value.code == "jd_hk_" + reason
    snapshot = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=1))
    assert snapshot.jd_order_state == "hk_" + reason
    assert snapshot.partial and not snapshot.parcels and not snapshot.order_summary
    assert "listOnly" not in str(snapshot)
