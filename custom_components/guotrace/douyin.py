"""Native HA inbox for individual Douyin logistics messages. No shopping session."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import re

from .const import DOMAIN, PLATFORM_DOUYIN
from .models import COMPLETED_STATUSES, Parcel, ParcelSnapshot, ParcelStatus, normalize_status

_LIMIT = 200
_CODE = r"(?:[A-Za-z0-9]{1,6}(?:-[A-Za-z0-9]{1,8}){1,3}|[0-9]{4,8})"
_CODE_PATTERN = re.compile(
    r"(?:取[件货]码|提货码)\s*[:：为]?\s*(" + _CODE + r")(?![a-zA-Z0-9-])"
    r"|凭\s*(" + _CODE + r")\s*(?:到|前往|领取|取件|取货|自提)"
)
_BILL = re.compile(
    r"(?:运单号|快递单号|物流单号)\s*[:：为]?\s*([A-Za-z0-9-]{8,40})(?![A-Za-z0-9*-])"
)
_LABELS = {
    "标题": "title", "商品": "title", "订单号": "order_id", "快递公司": "carrier",
    "运单号": "tracking", "物流单号": "tracking", "快递单号": "tracking",
    "取件码": "code", "取货码": "code", "提货码": "code", "驿站": "station",
    "取件点": "station", "物流": "logistics", "状态": "status",
}
_LABEL = re.compile(r"\s*([^:：]{1,6})\s*[:：]\s*(.*?)\s*")
_CARRIER = re.compile(r"顺丰速运|顺丰快递|中通快递|圆通速递|韵达快递|申通快递|极兔速递|京东物流|邮政快递|菜鸟速递|德邦快递")
_STATION = re.compile(
    r"(?:已放至|已放入|已存放至|已暂存至|已存放在|已送达|已到达|请到|请前往|凭[0-9A-Za-z-]+到)"
    r"[：:]?\s*([^，,。；;！!、\n]{2,64}?)(?=，|,|。|；|;|！|!|请|凭|领取|取件|取货|自提|$)"
)
_NAMES = {
    ParcelStatus.PENDING_SHIPMENT: "待发货", ParcelStatus.IN_TRANSIT: "运输中",
    ParcelStatus.OUT_FOR_DELIVERY: "派送中", ParcelStatus.READY_FOR_PICKUP: "待取件",
    ParcelStatus.DELIVERED: "已签收", ParcelStatus.PICKED_UP: "已取件",
    ParcelStatus.RETURNED: "已退回", ParcelStatus.CANCELLED: "已取消",
    ParcelStatus.EXCEPTION: "异常", ParcelStatus.UNKNOWN: "待查物流",
}


def _digest(*parts: str) -> str:
    return sha256("\0".join(parts).encode()).hexdigest()


def _text(value: str, limit: int) -> str:
    if len(value) > limit or "\x00" in value:
        raise ValueError("field")
    return " ".join(value.split())


def parse_notice(text: str, account_id: str, *, manual: bool = True) -> dict:
    """Retain only structured details. Discard original notification and phone numbers."""
    if not isinstance(text, str) or len(text) > 1800 or re.search(
        r"(?i)验证码|动态口令|登录码|支付密码|(?:cookie|authorization|sessionid|access_token|csrf|passport_auth)[\s:=]", text
    ):
        raise ValueError("notice")
    fields = {}
    for line in text.splitlines():
        matched = _LABEL.fullmatch(line)
        field = _LABELS.get(matched[1].strip()) if matched else None
        if field and field in fields:
            raise ValueError("multiple")
        if field:
            fields[field] = matched[2]
    codes = {v or w for v, w in _CODE_PATTERN.findall(text)}
    numbers = {v.upper() for v in _BILL.findall(text)}
    if len(codes) > 1 or len(numbers) > 1:
        raise ValueError("multiple")
    code = next(iter(codes), "")
    if code and not re.search(r"[0-9]", code):
        raise ValueError("code")
    tracking = next(iter(numbers), "")
    order = _text(fields.get("order_id", ""), 80) if manual else ""
    if tracking and not re.search(r"\d", tracking):
        raise ValueError("tracking")
    if not (tracking or order or code):
        raise ValueError("identity")
    if fields.get("tracking") and not tracking or fields.get("code") and not code:
        raise ValueError("invalid")
    title = _text(fields.get("title", ""), 160) or "抖音包裹"
    station = _text(fields.get("station", ""), 90)
    if not station and (match := _STATION.search(text)):
        if code or re.search("驿站|自提点|快递柜|服务点|代收点", match[1]):
            station = match[1].strip()
    station = re.split(r"联系电话|联系方式|取[件货]码|\d{11}", station)[0].strip()
    carrier = _text(fields.get("carrier", ""), 35)
    if not carrier and (match := _CARRIER.search(text)):
        carrier = match[0]
    # Never classify by a product title, an order ID or a station name.
    message = "\n".join(
        line for line in text.splitlines()
        if not (m := _LABEL.fullmatch(line)) or _LABELS.get(m[1].strip()) not in
        {"title", "order_id", "station", "carrier"}
    )
    label = _text(fields.get("status", ""), 70)
    status = normalize_status(label, message, code, station)
    if label in ("已取件", "已取走", "已领取") or message.strip() in ("已取件", "已取走"):
        status = ParcelStatus.PICKED_UP
    elif code and status in (ParcelStatus.UNKNOWN, ParcelStatus.IN_TRANSIT):
        status = ParcelStatus.READY_FOR_PICKUP
    elif status == ParcelStatus.UNKNOWN and re.search("待取件|待自提|已到驿站", message):
        status = ParcelStatus.READY_FOR_PICKUP
    if status == ParcelStatus.UNKNOWN and (not manual or not tracking):
        raise ValueError("status")
    if not tracking and not order and status != ParcelStatus.READY_FOR_PICKUP:
        raise ValueError("code_without_pickup")
    key = _digest(account_id, tracking or order or _digest(station, code, title))
    return {
        "title": title, "carrier": carrier, "tracking": tracking, "order_key": key,
        "state": status.value, "manual": manual,
        "station": station if status == ParcelStatus.READY_FOR_PICKUP else "",
        "code": code if status == ParcelStatus.READY_FOR_PICKUP else "",
    }


def inbox_store(hass, entry_id: str):
    from homeassistant.helpers.storage import Store

    return Store(hass, 1, f"{DOMAIN}.douyin.{entry_id}", private=True)


class DouyinInbox:
    """Local, isolated order records. Never present a synthetic number as a waybill."""

    platform = PLATFORM_DOUYIN

    def __init__(self, account_id, store):
        self.account_id = account_id
        self.store = store

    def _snapshot(self, name, data):
        parcels = []
        for row in data.get("rows", []):
            status = ParcelStatus(row["state"])
            parcels.append(Parcel(
                account_id=self.account_id, account_name=name, source=self.platform,
                tracking_number=row["tracking"], order_key=row["order_key"], title=row["title"],
                carrier=row["carrier"], canonical_status=status, raw_status=_NAMES[status],
                pickup_code=row["code"], pickup_station=row["station"],
                latest_event=_NAMES[status], order_time=row["received"],
            ))
        return ParcelSnapshot(
            self.account_id, name, parcels, data.get("updated", ""), platform=self.platform,
            warning="" if data.get("updated") else "等待抖音物流通知，或点「导入抖音」粘贴取件信息。",
        )

    async def read(self, name):
        return self._snapshot(name, await self.store.async_load() or {})

    async def receive(self, body, name, *, manual=False):
        previous = await self.store.async_load() or {}
        rows = {row["order_key"]: row for row in previous.get("rows", [])}
        now = datetime.now(timezone.utc).isoformat()
        if manual and body.get("clear") is True:
            rows = {k: row for k, row in rows.items() if not row["manual"]}
        elif manual and body.get("parcel_id"):
            parcel = next((p for p in self._snapshot(name, previous).parcels
                           if p.parcel_id == body["parcel_id"]), None)
            if not parcel or parcel.canonical_status != ParcelStatus.READY_FOR_PICKUP:
                raise ValueError("changed")
            rows[parcel.order_key] = dict(rows[parcel.order_key], state="picked_up", station="", code="", received=now)
        else:
            value = body.get("text")
            if not isinstance(value, str) or len(value) > 6000:
                raise ValueError("input")
            blocks = re.split(r"\n\s*\n", value.strip()) if manual else [value]
            if len(blocks) > 20:
                raise ValueError("batch")
            batch = set()
            for block in blocks:
                row = parse_notice(block, self.account_id, manual=manual)
                key = row["order_key"]
                if key in batch:
                    raise ValueError("duplicate")
                batch.add(key)
                old = rows.get(key, {})
                if old:
                    if not manual and ParcelStatus(old["state"]) in COMPLETED_STATUSES:
                        continue
                    if row["title"] == "抖音包裹":
                        row["title"] = old["title"]
                    row["carrier"] = row["carrier"] or old["carrier"]
                    row["manual"] = old["manual"] and manual
                    if all(old.get(field) == new for field, new in row.items()):
                        continue
                rows[key] = dict(row, received=now)
        while len(rows) > _LIMIT:
            closed = [r for r in rows.values() if ParcelStatus(r["state"]) in COMPLETED_STATUSES]
            if not closed:
                raise ValueError("limit")
            rows.pop(min(closed, key=lambda r: r["received"])["order_key"])
        if previous.get("rows", []) == list(rows.values()):
            return self._snapshot(name, previous)
        data = {"rows": list(rows.values()), "updated": now}
        snapshot = self._snapshot(name, data)
        await self.store.async_save(data)
        return snapshot


def notification_text(state) -> str:
    """Only the explicitly selected HA entity can supply a delivery notice."""
    if not state or state.state in ("unknown", "unavailable", "") or state.attributes.get("restored"):
        return ""
    attrs = state.attributes
    package = attrs.get("package") or attrs.get("package_name")
    if package and package not in ("com.ss.android.ugc.aweme", "com.ss.android.ugc.aweme.lite"):
        return ""
    return str(attrs.get("android.bigText") or attrs.get("android.text") or state.state)


def register_receiver(hass, coordinator):
    """Listen to changes only. Never replay a restored or pre-existing notification."""
    from homeassistant.helpers.event import async_track_state_change_event

    entity = coordinator.entry.data["douyin_entity"]

    async def receive(event):
        current = notification_text(event.data.get("new_state"))
        if not current or current == notification_text(event.data.get("old_state")):
            return
        try:
            await coordinator.async_receive_douyin({"text": current})
        except ValueError:
            return  # Unrelated or ambiguous notifications stay out of the inbox.

    coordinator.entry.async_on_unload(async_track_state_change_event(hass, [entity], receive))
