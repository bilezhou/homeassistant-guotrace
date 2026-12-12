"""Parse a user-selected request from the official shopping site, as text only."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from .api import CainiaoAuthError, format_cookie_header, parse_cookie_header
from .const import CONF_ACCESS_TOKEN, CONF_COOKIE, PLATFORM_JD, PLATFORM_PDD

LOGIN_PAGES = {
    PLATFORM_JD: "https://order.jd.com/center/list.action",
    PLATFORM_PDD: "https://mobile.yangkeduo.com/orders.html",
}
_DOMAINS = {
    PLATFORM_JD: ("jd.com",),
    PLATFORM_PDD: ("pinduoduo.com", "pinduoduo.net", "yangkeduo.com"),
}


def _check_origin(platform: str, source: str) -> None:
    try:
        url = urlsplit(source)
        if url.scheme == "https" and url.port in {None, 443} and url.username is None:
            host = url.hostname or ""
            if any(host == d or host.endswith("." + d) for d in _DOMAINS[platform]):
                return
    except ValueError:
        pass
    raise CainiaoAuthError("请复制对应平台官方网页的请求")


def import_session(platform: str, value: str) -> dict[str, str]:
    """Discard the URL, unrelated headers, and body. Never contact a pasted URL."""
    value = value.strip()
    if not value or len(value) > 65536 or platform not in LOGIN_PAGES:
        raise CainiaoAuthError("请选择已登录的订单请求")
    headers: dict[str, str] = {}
    if re.match(r"(?i)^curl(?:\.exe)?\s", value):
        # DevTools cURL (bash or cmd). Never run commands or read files.
        if '^"' in value:
            value = re.sub(r'\^(["&%|<>()^])', r'\1', value)
        value = value.replace("^\r\n", " ").replace("\\\n", " ")
        url = re.match(r"""(?i)^curl(?:\.exe)?\s+['"]?(https://[^'"\s]+)""", value)
        if not url:
            raise CainiaoAuthError("未识别请求来源")
        _check_origin(platform, url[1])
        for match in re.finditer(r"""(?:^|\s)(-b|--cookie|-H|--header)\s+(['"])([^\r\n]*?)\2""", value):
            if match[1] in {"-b", "--cookie"}:
                headers["cookie"] = match[3]
            else:
                key, _, content = match[3].partition(":")
                headers[key.lower()] = content.strip()
    else:
        for line in value.splitlines():
            key, _, content = line.partition(":")
            key = key.strip().lower()
            if key in {"request url", "请求网址", "请求 url"}:
                _check_origin(platform, content.strip())
            if key in {"cookie", "accesstoken"}:
                headers[key] = content.strip()
        if not headers and len(value.splitlines()) == 1:
            headers["cookie"] = value
    raw_cookie = headers.get("cookie", "")
    cookies = parse_cookie_header(raw_cookie)
    if platform == PLATFORM_JD:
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
    raise CainiaoAuthError("请求中没有本平台的登录信息")
