"""Regression tests for the Taobao confirmation step."""

import asyncio
from http.cookies import SimpleCookie
import json
from types import SimpleNamespace

import pytest
from yarl import URL


def response(data=None, *, status=200, location="", cookie=""):
    async def chunks(_size):
        body = json.dumps({"content": {"data": data}}).encode()
        yield body[:8]
        yield body[8:]

    class Response:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            pass

    result = Response()
    result.status = status
    result.headers = {"Location": location} if location else {}
    result.cookies = SimpleCookie(cookie)
    result.content = SimpleNamespace(iter_chunked=chunks)
    return result


class Session:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []

    def request(self, method, url, **kwargs):
        self.requests.append((method, url, kwargs["cookies"]))
        result = next(self.responses)
        result.url = URL(url)
        return result


def test_confirmation_keeps_scoped_cookies_and_ignores_unrelated_hops(qr_login):
    async def run():
        session = Session(
            response(cookie="anonymous=sample; Path=/; Secure"),
            response({"t": 1, "ck": "example", "codeContent": "https://login.m.taobao.com/qr"}),
            response({"qrCodeStatus": "NEW"}),
            response(
                {
                    "qrCodeStatus": "CONFIRMED",
                    "asyncUrls": [
                        "https://example.invalid/no",
                        "https://www.taobao.com/redirect",
                    ],
                    "iframeRedirect": "false",
                },
                cookie="unb=sample-user; Domain=taobao.com; Path=/; Secure",
            ),
            response(status=302, location="http://www.taobao.com/no"),
        )
        login = qr_login.TaobaoQrLogin(session)
        assert (await login.async_start()).status == "NEW"
        assert (await login.async_check()).status == "CONFIRMED"
        assert login.cookie_header == "unb=sample-user"
        assert (await login.async_check()).status == "CONFIRMED"
        assert len(session.requests) == 5
        assert set(session.requests[-1][2]) == {"unb"}

    asyncio.run(run())


def test_confirmation_stops_for_platform_verification(qr_login):
    async def run():
        session = Session(
            response(),
            response({"t": 1, "ck": "example", "codeContent": "https://login.m.taobao.com/qr"}),
            response({"qrCodeStatus": "NEW"}),
            response(
                {
                    "qrCodeStatus": "CONFIRMED",
                    "iframeRedirect": True,
                    "iframeRedirectUrl": "https://login.taobao.com/manual-check",
                }
            ),
        )
        login = qr_login.TaobaoQrLogin(session)
        await login.async_start()
        with pytest.raises(qr_login.CainiaoVerificationRequired):
            await login.async_check()
        assert len(session.requests) == 4

    asyncio.run(run())


def test_new_challenge_forgets_confirmed_account(qr_login):
    """Renewing a QR code cannot silently use the already confirmed account."""
    async def run():
        session = Session(
            response(),
            response({"t": 1, "ck": "first", "codeContent": "https://login.m.taobao.com/first"}),
            response({"qrCodeStatus": "NEW"}),
            response({"qrCodeStatus": "CONFIRMED"},
                     cookie="unb=first; Domain=taobao.com; Path=/; Secure"),
            response(),
            response({"t": 2, "ck": "second", "codeContent": "https://login.m.taobao.com/second"}),
            response({"qrCodeStatus": "NEW"}),
            response({"qrCodeStatus": "NEW"}),
            response({"qrCodeStatus": "CONFIRMED"},
                     cookie="unb=second; Domain=taobao.com; Path=/; Secure"),
        )
        login = qr_login.TaobaoQrLogin(session)
        await login.async_start()
        assert (await login.async_check()).status == "CONFIRMED"
        assert login.cookie_header == "unb=first"
        assert (await login.async_start()).code_content.endswith("/second")
        assert not login.cookie_header
        assert (await login.async_check()).status == "NEW"
        assert (await login.async_check()).status == "CONFIRMED"
        assert login.cookie_header == "unb=second"
        assert all("unb" not in r[2] for r in session.requests[4:])

    asyncio.run(run())


def challenge(name):
    return (
        response(),
        response({"t": 1, "ck": name, "codeContent": f"https://login.m.taobao.com/{name}"}),
    )


@pytest.mark.parametrize(("elapsed", "expected", "requests"), [
    (181, "LOCAL_TIMEOUT", 3),
    (15, "EXPIRED", 4),
])
def test_local_timeout_is_not_reported_as_a_platform_expiry(qr_login, elapsed, expected, requests):
    async def run():
        session = Session(
            *challenge("shown"), response({"qrCodeStatus": "NEW"}),
            response({"qrCodeStatus": "EXPIRED"}),
        )
        login = qr_login.TaobaoQrLogin(session)
        await login.async_start()
        login._created_at -= elapsed
        result = await login.async_check()
        assert len(session.requests) == requests
        assert result.status == expected

    asyncio.run(run())


def test_already_expired_code_is_replaced_before_display(qr_login):
    async def run():
        session = Session(
            *challenge("stale"), response({"qrCodeStatus": "EXPIRED"}),
            *challenge("fresh"), response({"qrCodeStatus": "NEW"}),
        )
        login = qr_login.TaobaoQrLogin(session)
        displayed = await login.async_start()
        assert displayed.code_content.endswith("/fresh")
        assert len(session.requests) == 6

    asyncio.run(run())


def test_retry_cannot_reissue_the_same_expired_image(qr_login):
    async def run():
        session = Session(
            *challenge("same"), response({"qrCodeStatus": "EXPIRED"}),
            *challenge("same"), response({"qrCodeStatus": "NEW"}),
        )
        login = qr_login.TaobaoQrLogin(session)
        with pytest.raises(qr_login.TaobaoQrRepeated):
            await login.async_start()
        assert len(session.requests) == 6
        assert not login.cookie_header
        with pytest.raises(qr_login.CainiaoAuthError):
            await login.async_check()

    asyncio.run(run())


@pytest.mark.parametrize("status", ["CONFIRMED", "CANCELED", "SCANED", "ERROR", "", "EXPIRED"])
def test_start_does_not_publish_used_or_invalid_challenges(qr_login, status):
    async def run():
        session = Session(
            *challenge("stale"),
            response({"qrCodeStatus": status, "asyncUrls": ["https://www.taobao.com/redirect"]}),
            *challenge("also-stale"), response({"qrCodeStatus": "EXPIRED"}),
        )
        login = qr_login.TaobaoQrLogin(session)
        with pytest.raises(qr_login.CainiaoResponseError):
            await login.async_start()
        assert len(session.requests) == (6 if status == "EXPIRED" else 3)
        assert not login.cookie_header
        with pytest.raises(qr_login.CainiaoAuthError):
            await login.async_check()

    asyncio.run(run())


def test_preflight_security_check_is_not_retried(qr_login):
    async def run():
        session = Session(*challenge("verify"), response({"iframeRedirect": True}))
        login = qr_login.TaobaoQrLogin(session)
        with pytest.raises(qr_login.CainiaoVerificationRequired):
            await login.async_start()
        assert len(session.requests) == 3

    asyncio.run(run())


def test_preflight_rate_limit_stops_without_retry(qr_login):
    async def run():
        session = Session(*challenge("slowdown"), response(status=429))
        login = qr_login.TaobaoQrLogin(session)
        with pytest.raises(qr_login.CainiaoRateLimitError):
            await login.async_start()
        assert len(session.requests) == 3

    asyncio.run(run())
