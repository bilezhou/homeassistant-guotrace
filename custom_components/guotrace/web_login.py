"""Parse a user-selected request from the official shopping site, as text only."""

from __future__ import annotations

import re
from urllib.parse import unquote, urlsplit

from .api import CainiaoAuthError, format_cookie_header, parse_cookie_header
from .const import (
    CONF_ACCESS_TOKEN, CONF_COOKIE, PLATFORM_CAINIAO, PLATFORM_JD, PLATFORM_PDD, PLATFORM_TAOBAO, PROVIDERS,
)

LOGIN_PAGES = {
    key: PROVIDERS[key]["configuration_url"] for key in (PLATFORM_JD, PLATFORM_PDD)
}
_DOMAINS = {
    PLATFORM_TAOBAO: ("taobao.com",),
    PLATFORM_CAINIAO: ("taobao.com",),
    PLATFORM_JD: ("jd.com",),
    PLATFORM_PDD: ("pinduoduo.com", "pinduoduo.net", "yangkeduo.com"),
}
_COOKIE_PAIR = re.compile(r"[\w!#$%&'*+.^\x60|~-]+=")
_CONTINUATION = re.compile(r";[ \t]*\r?\n[ \t]*(?=" + _COOKIE_PAIR.pattern + r")")


class SessionImportError(CainiaoAuthError):
    """A translation key describing a local paste error, never the pasted data."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _unwrap(value: str) -> str:
    """Unwrap only a cookie continuation, never an unrelated header or request body."""
    return _CONTINUATION.sub("; ", value)


def manual_cookie(value: str) -> str:
    """Accept a Cookie field or its value, including a plain PDD token."""
    raw = re.sub(r"(?i)^cookie[ \t]*[:：]\s*", "", value.strip(), count=1)
    raw = _unwrap(raw)
    if (
        not raw or len(raw) > 65536 or len(raw.splitlines()) != 1
        or re.match(r"(?i)^curl(?:\.exe)?\s", raw)
        or re.match(r"^[\w-]+[ \t]*[:：]", raw)
    ):
        raise CainiaoAuthError("invalid_auth")
    return raw


def _check_origin(platform: str, source: str) -> None:
    try:
        url = urlsplit(source)
        if url.scheme == "https" and url.port in {None, 443} and url.username is None:
            host = url.hostname or ""
            if any(host == d or host.endswith("." + d) for d in _DOMAINS[platform]):
                return
    except ValueError:
        pass
    raise SessionImportError("web_wrong_site")


def _browser_headers(platform: str, value: str) -> dict[str, str]:
    """Recognize copied DevTools fields even when the label is on its own line."""
    lines = _unwrap(value).splitlines()
    if len(lines) == 1 and _COOKIE_PAIR.match(lines[0]):
        return {"cookie": lines[0]}
    headers = {}
    for index, line in enumerate(lines):
        if not line.strip():
            break
        field = re.match(
            r"^\s*(request url|请求网址|请求 url|cookie|accesstoken)\s*[:：]\s*(.*)$", line, re.I
        )
        if not field:
            continue
        key, content = field[1].lower(), field[2].strip()
        if not content and index + 1 < len(lines):
            content = lines[index + 1].strip()
        if key == "cookie":
            if _COOKIE_PAIR.match(content):
                headers[key] = content
        elif key == "accesstoken":
            if content and not re.search(r"[\s:：;]", content):
                headers[key] = content
        else:
            _check_origin(platform, content)
            headers["origin_host"] = urlsplit(content).hostname or ""
    return headers


def import_session(platform: str, value: str) -> dict[str, str]:
    """Discard the URL, unrelated headers, and body. Never contact a pasted URL."""
    value = value.strip()
    if not value or len(value) > 65536 or platform not in _DOMAINS:
        raise SessionImportError("web_missing_session")
    headers: dict[str, str] = {}
    if re.match(r"(?i)^curl(?:\.exe)?\s", value):
        # DevTools cURL (bash or cmd). Never run commands or read files.
        if '^"' in value:
            value = re.sub(r'\^(["&%|<>()^])', r'\1', value)
        value = re.sub(r"[\\^]\r?\n", " ", value)
        url = re.match(r"""(?i)^curl(?:\.exe)?\s+['"]?(https://[^'"\s]+)""", value)
        if not url:
            raise SessionImportError("web_wrong_site")
        _check_origin(platform, url[1])
        headers["origin_host"] = urlsplit(url[1]).hostname or ""
        for match in re.finditer(
            r"""(?:^|\s)(-b|--cookie|-H|--header)(?:\s+|=)(['"])([^\r\n]*?)\2""", value
        ):
            if match[1] in {"-b", "--cookie"}:
                headers["cookie"] = match[3]
            else:
                key, _, content = match[3].partition(":")
                if key.strip().lower() in {"cookie", "accesstoken"}:
                    headers[key.strip().lower()] = content.strip()
    else:
        headers = _browser_headers(platform, value)
    raw_cookie = headers.get("cookie", "")
    if any(ord(c) < 32 and c != "\t" for c in raw_cookie):
        raise SessionImportError("web_no_cookie")
    cookies = parse_cookie_header(raw_cookie)
    if not cookies and not (platform == PLATFORM_PDD and headers.get("accesstoken")):
        raise SessionImportError("web_no_cookie")
    if platform in (PLATFORM_TAOBAO, PLATFORM_CAINIAO):
        if not any(cookies.get(k) for k in (
            "unb", "lgc", "tracknick", "_nk_", "uid", "user_id", "cookie2", "_m_h5_tk",
            "sgcookie", "cookie17", "cookie1", "uc1", "_tb_token_",
        )):
            raise SessionImportError("web_taobao_incomplete")
        return {CONF_COOKIE: raw_cookie}
    if platform == PLATFORM_JD:
        if all(cookies.get(k) for k in ("pt_key", "pt_pin", "thor", "pin")):
            if unquote(cookies["pin"]) != unquote(cookies["pt_pin"]):
                raise SessionImportError("web_mixed_accounts")
            # A desktop request may also carry old mobile cookies. Keep the
            # desktop session only when the validated request identifies it.
            if headers.get("origin_host") == "order.jd.com":
                return {CONF_COOKIE: format_cookie_header({
                    k: v for k, v in cookies.items() if k not in ("pt_key", "pt_pin")
                })}
        for pair in (("pt_key", "pt_pin"), ("thor", "pin")):
            if all(cookies.get(name) for name in pair):
                # A desktop JD session is the complete order-page Cookie.
                # Do not replay any other headers, URL, options, or request body.
                if pair[0] == "thor":
                    return {CONF_COOKIE: raw_cookie}
                return {CONF_COOKIE: format_cookie_header({name: cookies[name] for name in pair})}
    elif platform == PLATFORM_PDD:
        token = cookies.get("PDDAccessToken") or headers.get("accesstoken")
        if token and not re.search(r"[\s;]", token):
            keep = {"PDDAccessToken": token}
            for name in ("pdd_user_id", "pdduid"):
                if cookies.get(name):
                    keep[name] = cookies[name]
            return {CONF_ACCESS_TOKEN: token, CONF_COOKIE: format_cookie_header(keep)}
    raise SessionImportError("web_jd_incomplete" if platform == PLATFORM_JD else "web_pdd_incomplete")
