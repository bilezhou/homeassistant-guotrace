"""Optional signed courier queries. Never pass marketplace credentials to these clients."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
from time import monotonic

from aiohttp import ClientSession, ClientTimeout, DummyCookieJar
from homeassistant.helpers.storage import Store

from .const import CONF_DETAIL_LIMIT, DATA_COORDINATORS, DEFAULT_DETAIL_LIMIT, DOMAIN
from .const import COURIER_SERVICES as SERVICES
from .models import COMPLETED_STATUSES, Parcel, ParcelStatus
from .visibility import DATA_VISIBILITY, EVENT_VISIBILITY, shipment_key


# A small shared list keeps guessed providers and arbitrary user input out of requests.
CARRIERS = {
    "zhongtong": ("中通快递", "ZTO"),
    "yuantong": ("圆通速递", "YTO"),
    "shentong": ("申通快递", "STO"),
    "yunda": ("韵达快递", "YD"),
    "shunfeng": ("顺丰速运", "SF"),
    "jtexpress": ("极兔速递", "JTSD"),
    "jd": ("京东物流", "JD"),
    "debangwuliu": ("德邦快递", "DBL"),
    "youzhengguonei": ("邮政快递包裹", "YZPY"),
    "ems": ("EMS", "EMS"),
    "danniao": ("丹鸟物流", "DNWL"),
}
K100 = "https://poll.kuaidi100.com/poll/query.do"
BIRD = "https://api.kdniao.com/Ebusiness/EbusinessOrderHandle.aspx"


def carrier_for(parcel) -> str:
    for code, (name, bird) in CARRIERS.items():
        if parcel.carrier_code.lower() in (code, bird.lower()) or name[:2] in parcel.carrier:
            return code
    prefix = re.match(r"^(SF|JT|JD|YT|ZTO|STO)\d{8,}$", parcel.tracking_number.upper())
    if prefix:
        return {
            "SF": "shunfeng",
            "JT": "jtexpress",
            "JD": "jd",
            "YT": "yuantong",
            "ZTO": "zhongtong",
            "STO": "shentong",
        }[prefix[1]]
    return ""


def _form(service, account, key, carrier, number):
    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    def digest(text):
        return hashlib.md5(text.encode("utf-8"), usedforsecurity=False).hexdigest()

    if service == "kuaidi100":
        param = encode({"com": carrier, "num": number})
        return K100, {
            "customer": account,
            "param": param,
            "sign": digest(param + key + account).upper(),
        }
    param = encode({"ShipperCode": CARRIERS[carrier][1], "LogisticCode": number})
    signature = base64.b64encode(digest(param + key).encode("ascii")).decode("ascii")
    return BIRD, {
        "RequestType": "8001" if service == "kdniao_8001" else "1002",
        "EBusinessID": account,
        "RequestData": param,
        "DataSign": signature,
        "DataType": "2",
    }


def _parse(service, payload, carrier, number):
    if not isinstance(payload, dict):
        return None
    if service == "kuaidi100":
        if str(payload.get("status")) != "200" or payload.get("com", carrier) != carrier:
            return None
        waybill = payload.get("nu")
        rows = payload.get("data", [])
    else:
        if (
            payload.get("Success") is not True
            or payload.get("ShipperCode", CARRIERS[carrier][1]) != CARRIERS[carrier][1]
        ):
            return None
        waybill = payload.get("LogisticCode")
        rows = payload.get("Traces", [])
    if str(waybill or "").upper() != number.upper() or not isinstance(rows, list):
        return None
    events = []
    for row in rows[:150]:
        if not isinstance(row, dict):
            continue
        if service == "kuaidi100":
            text = row.get("context")
            stamp = row.get("ftime") or row.get("time")
        else:
            text = row.get("AcceptStation")
            stamp = row.get("AcceptTime")
        if isinstance(text, str) and text.strip():
            events.append(
                {"time": str(stamp or "")[:40].replace("/", "-"), "text": text.strip()[:1000]}
            )
    return events


async def query(service, account, key, carrier, number):
    url, fields = _form(service, account, key, carrier, number)
    async with ClientSession(
        cookie_jar=DummyCookieJar(), timeout=ClientTimeout(total=10)
    ) as session:
        async with session.post(url, data=fields, allow_redirects=False) as response:
            if response.status != 200:
                return None
            raw = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                raw.extend(chunk)
                if len(raw) > 1024 * 1024:
                    return None
    return _parse(service, json.loads(raw.decode("utf-8-sig")), carrier, number)


class CourierFallback:
    """A single disabled-by-default provider, shared budget and per-waybill cache."""

    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, "guotrace.courier", private=True)
        self.settings = {}
        self.cache = {}
        self.lock = asyncio.Lock()
        self.next_request = 0.0
        self.cursor = 0

    @property
    def service(self):
        value = self.settings.get("service")
        return value if value in SERVICES else "off"

    async def configure(self, data):
        service = data["service"]
        saved = {}
        if service != "off":
            if service not in SERVICES:
                return False
            previous = self.settings if self.service == service else {}
            account = data.get("customer", "").strip() or previous.get("customer", "")
            key = data.get("api_key", "").strip()
            if not key and account == previous.get("customer"):
                key = previous.get("api_key", "")
            if not account or not key or len(account) > 128 or len(key) > 256:
                return False
            saved = {
                "service": service,
                "customer": account,
                "api_key": key,
                "automatic": bool(data.get("automatic")),
            }
        await self.store.async_save(saved)
        self.settings = saved
        self.cache.clear()
        self.hass.bus.async_fire(EVENT_VISIBILITY)
        return True

    def _matches(self, parcel):
        number = parcel.tracking_number.upper()
        if not re.fullmatch(r"[A-Z0-9-]{8,40}", number) or not any(c.isdigit() for c in number):
            return []
        domain = self.hass.data[DOMAIN]
        visibility = domain.get(DATA_VISIBILITY)
        hidden = visibility.hidden if visibility else frozenset()
        if shipment_key(parcel) in hidden:
            return []
        matches = []
        for coord in domain[DATA_COORDINATORS].values():
            if coord.data is None:
                continue
            for row in coord.data.parcels:
                if row.tracking_number.upper() != number:
                    continue
                if row.order_key in hidden or not coord.last_update_success:
                    return []
                matches.append((coord, row))
        if not any(row is parcel for _, row in matches):
            return []
        return matches

    def cached(self, parcel):
        key = shipment_key(parcel)
        cached = self.cache.get(key)
        if cached and cached[0] > monotonic():
            return cached[1]
        self.cache.pop(key, None)
        return None

    async def personal_lookup(self, number, provider, carrier, still_current):
        """User-confirmed single lookup. Never store private results in the shared cache."""
        settings = self.settings
        if (self.service == "off" or provider != self.service or carrier not in CARRIERS
                or not re.fullmatch(r"(?=[A-Z0-9-]*[0-9])[A-Z0-9-]{8,40}", number)):
            return {"state": "unavailable"}
        key = shipment_key(Parcel("", "", number))

        def eligible():
            domain = self.hass.data[DOMAIN]
            visibility = domain.get(DATA_VISIBILITY)
            if settings is not self.settings or not still_current() or (visibility and key in visibility.hidden):
                return False
            # If an account already has this number, use the normal account lookup instead.
            return not any(
                shipment_key(row) == key for coord in domain.get(DATA_COORDINATORS, {}).values()
                if coord.data for row in coord.data.parcels
            )

        async with self.lock:
            if not eligible():
                return {"state": "not_eligible"}
            if self.next_request > monotonic():
                return {"state": "busy", "retry_after": max(1, int(self.next_request - monotonic()) + 1)}
            self.next_request = monotonic() + 2
            try:
                events = await query(provider, settings["customer"], settings["api_key"], carrier, number)
            except Exception:
                events = None
            if not eligible():
                return {"state": "not_eligible"}
            if events is None:
                self.next_request = monotonic() + 60
                return {"state": "api_failed"}
            return {"state": "ready" if events else "api_empty", "timeline": events,
                    "timeline_source": provider, "carrier": CARRIERS[carrier][0]}

    async def resolve(self, parcel, provider="", carrier="", *, automatic=False):
        """Exhaust local and paired sources before offering a paid query."""
        settings = self.settings
        service = self.service
        matches = self._matches(parcel)
        if service == "off" or not matches or (automatic and not settings.get("automatic")):
            return {"state": "missing"}
        matches.sort(key=lambda item: item[1] is not parcel)
        for _, row in matches:
            if row.timeline:
                return {
                    "state": "ready",
                    "timeline": [e.as_dict() for e in row.timeline],
                    "timeline_source": row.timeline_source
                    or ("matched" if row is not parcel else ""),
                }
        for coord, row in matches:
            result = await coord.async_timeline(row.parcel_id)
            if result.get("timeline"):
                if row is not parcel and not result.get("timeline_source"):
                    result = {**result, "timeline_source": "matched"}
                return result
            if result.get("state") not in ("empty", "unsupported", "no_trace"):
                return result
            if coord.supplement.entry_id not in (None, "", "off") and (
                not coord.supplement._paired() or coord.supplement._cached(row) is None
            ):
                return {"state": "unavailable"}
        if {id(r) for _, r in self._matches(parcel)} != {id(r) for _, r in matches}:
            return {"state": "missing"}
        carrier = next((code for _, row in matches if (code := carrier_for(row))), carrier)
        if cached := self.cached(parcel):
            return cached
        if provider != service or carrier not in CARRIERS:
            return {
                "state": "api_offer",
                "provider": service,
                "carrier_id": carrier,
                "carriers": {k: v[0] for k, v in CARRIERS.items()},
            }
        async with self.lock:
            if cached := self.cached(parcel):
                return cached
            current = self._matches(parcel)
            if (
                settings is not self.settings
                or not current
                or any(p.timeline for _, p in current)
                or {id(r) for _, r in current} != {id(r) for _, r in matches}
            ):
                return {"state": "missing"}
            if self.next_request > monotonic():
                return {
                    "state": "busy",
                    "retry_after": max(1, int(self.next_request - monotonic()) + 1),
                }
            self.next_request = monotonic() + 2
            try:
                events = await query(
                    service,
                    settings["customer"],
                    settings["api_key"],
                    carrier,
                    parcel.tracking_number,
                )
            except Exception:
                events = None
            if settings is not self.settings or not self._matches(parcel):
                return {"state": "missing"}
            if events is None:
                result = {"state": "api_failed"}
                self.next_request = monotonic() + 60
            elif not events:
                result = {"state": "api_empty"}
            else:
                result = {
                    "state": "ready",
                    "timeline": events,
                    "timeline_source": service,
                    "carrier": CARRIERS[carrier][0],
                }
            ttl = 86400 if events and parcel.canonical_status in COMPLETED_STATUSES else 3600
            if len(self.cache) >= 512:
                self.cache.pop(next(iter(self.cache)))
            self.cache[shipment_key(parcel)] = (monotonic() + ttl, result)
            if events and not automatic:
                self.hass.bus.async_fire(EVENT_VISIBILITY)
            return result

    async def poll(self, _now):
        """At most one new external lookup per tick, across all dashboards."""
        if self.service == "off" or not self.settings.get("automatic") or self.lock.locked():
            return
        candidates = {}
        for coord in list(self.hass.data[DOMAIN][DATA_COORDINATORS].values()):
            if (
                not coord.data
                or not coord.last_update_success
                or not int(coord.entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT))
            ):
                continue
            for parcel in coord.data.parcels:
                if parcel.canonical_status not in (
                    ParcelStatus.IN_TRANSIT,
                    ParcelStatus.OUT_FOR_DELIVERY,
                    ParcelStatus.EXCEPTION,
                ):
                    continue
                if parcel.timeline or self.cached(parcel) or not carrier_for(parcel):
                    continue
                matches = self._matches(parcel)
                if matches and not any(p.timeline for _, p in matches):
                    candidates.setdefault(shipment_key(parcel), parcel)
        if candidates:
            parcel = list(candidates.values())[self.cursor % len(candidates)]
            self.cursor += 1
            result = await self.resolve(parcel, self.service, automatic=True)
            if result.get("timeline") and self.cached(parcel):
                self.hass.bus.async_fire(EVENT_VISIBILITY)
