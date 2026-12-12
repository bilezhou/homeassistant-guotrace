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
        assert len(session.requests) == 4
        assert set(session.requests[-1][2]) == {"unb"}

    asyncio.run(run())


def test_confirmation_stops_for_platform_verification(qr_login):
    async def run():
        session = Session(
            response(),
            response({"t": 1, "ck": "example", "codeContent": "https://login.m.taobao.com/qr"}),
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
        assert len(session.requests) == 3

    asyncio.run(run())
