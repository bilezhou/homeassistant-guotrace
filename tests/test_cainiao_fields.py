"""List and tracking details from the Cainiao format, using synthetic data."""

import asyncio
from datetime import datetime, timedelta, timezone
import importlib
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from multidict import CIMultiDict
import pytest


@pytest.fixture
def client(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    return api.CainiaoClient(None, "userId=test")


def _list_response(code, *cookies):
    body = json.dumps({"ret": [code], "data": {"packages": []}}).encode()
    response = MagicMock()
    response.__aenter__.return_value = SimpleNamespace(
        status=200, headers=CIMultiDict(("Set-Cookie", value) for value in cookies),
        read=AsyncMock(return_value=body),
    )
    return response


@pytest.mark.parametrize("change", [
    "_m_h5_tk_enc=renewed; Path=/; Secure",
    "_m_h5_tk=sample_200; Path=/; Secure",
])
def test_validate_uses_a_refreshed_pair_even_if_signing_prefix_is_unchanged(qr_login, change):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    session.get.side_effect = [
        _list_response("FAIL_SYS_TOKEN_EXPIRED", change), _list_response("SUCCESS"),
    ]
    client = api.CainiaoClient(session, "unb=demo; _m_h5_tk=sample_100; _m_h5_tk_enc=old")
    result = asyncio.run(client.async_validate())
    assert session.get.call_count == 2
    assert change.split(";")[0] in result.cookie
    assert session.get.call_args.kwargs["headers"]["Cookie"] == result.cookie


@pytest.mark.parametrize(("code", "change", "error"), [
    ("FAIL_SYS_TOKEN_EMPTY", "unrelated=other", "CainiaoTokenError"),
    ("FAIL_SYS_TOKEN_EXPIRED", "_m_h5_tk_enc=; Max-Age=0", "CainiaoTokenError"),
    ("FAIL_SYS_SESSION_EXPIRED", "_m_h5_tk_enc=renewed", "CainiaoSessionExpired"),
    ("FAIL_SYS_USER_VALIDATE", "_m_h5_tk_enc=renewed", "CainiaoVerificationRequired"),
    ("FAIL_SYS_ILLEGAL_ACCESS", "_m_h5_tk_enc=renewed", "CainiaoAuthError"),
])
def test_no_retry_without_a_usable_refresh_or_on_auth_denial(qr_login, code, change, error):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    session.get.return_value = _list_response(code, change)
    client = api.CainiaoClient(session, "unb=demo; _m_h5_tk=sample_100; _m_h5_tk_enc=old")
    with pytest.raises(getattr(api, error)):
        asyncio.run(client.async_validate())
    assert session.get.call_count == 1


def test_repeated_refreshes_stop_at_three_requests(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    session.get.side_effect = [
        _list_response("FAIL_SYS_TOKEN_EXOIRED::expired", f"_m_h5_tk=sample_{n}; Path=/")
        for n in (1, 2, 3)
    ]
    with pytest.raises(api.CainiaoTokenError):
        asyncio.run(api.CainiaoClient(session, "unb=demo").async_validate())
    assert session.get.call_count == 3


def test_failed_retry_and_changed_owner_cannot_commit_a_rotation(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    original = "unb=same; _m_h5_tk=sample_100; _m_h5_tk_enc=old"
    client = api.CainiaoClient(session, original)
    session.get.side_effect = [
        _list_response("FAIL_SYS_TOKEN_EXPIRED", "_m_h5_tk_enc=new; Path=/"),
        _list_response("FAIL_SYS_SESSION_EXPIRED"),
        _list_response("SUCCESS", "_m_h5_tk_enc=new; Path=/", "unb=other; Path=/"),
        _list_response("SUCCESS", "_m_h5_tk=bad; Path=/; Domain=example.org"),
    ]
    for error in (api.CainiaoSessionExpired, api.CainiaoAuthError):
        with pytest.raises(error):
            asyncio.run(client.async_validate())
        assert client.cookie_header == original
    assert asyncio.run(client.async_validate()).cookie == original


@pytest.mark.parametrize("success", [True, False])
def test_rotation_with_browser_priority_commits_only_after_success(qr_login, success):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    original = "unb=demo; cookie2=old; _m_h5_tk=sample_100; _m_h5_tk_enc=old"
    session = MagicMock()
    session.get.side_effect = [
        _list_response("FAIL_SYS_TOKEN_EXPIRED",
                       "_m_h5_tk=sample_200; Path=/; Priority=High; Secure",
                       "cookie2=new; Path=/; Domain=.taobao.com; Secure; HttpOnly; Priority=Medium"),
        _list_response("SUCCESS" if success else "FAIL_SYS_SESSION_EXPIRED",
                       "_m_h5_tk_enc=fresh; Path=/; Priority=low; Secure"),
    ]
    client = api.CainiaoClient(session, original)
    if not success:
        with pytest.raises(api.CainiaoSessionExpired):
            asyncio.run(client.async_validate())
        assert client.cookie_header == original
        return
    validated = asyncio.run(client.async_validate())
    assert "cookie2=old" in session.get.call_args.kwargs["headers"]["Cookie"]
    assert api.parse_cookie_header(validated.cookie) == {
        "unb": "demo", "cookie2": "new", "_m_h5_tk": "sample_200", "_m_h5_tk_enc": "fresh",
    }
    assert api.CainiaoClient(None, validated.cookie).account_id == client.account_id


def test_rotation_never_changes_cookie_derived_account(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    session.get.return_value = _list_response("SUCCESS", "cookie2=other; Path=/; Secure")
    with pytest.raises(api.CainiaoAuthError):
        asyncio.run(api.CainiaoClient(session, "cookie2=original").async_validate())


def test_login_rotation_rejects_conflicts_and_unsafe_cookie_scope(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    original = "unb=demo; cookie2=original"
    session = MagicMock()
    session.get.side_effect = [
        _list_response("SUCCESS", "cookie2=a; Path=/", "cookie2=b; Path=/"),
        _list_response("SUCCESS", "cookie2=new; Path=/; Domain=invalid.example; Priority=low",
                       "cookie2=hidden; Path=/; Partitioned; Secure", "unrelated=ignore; Path=/"),
        _list_response("SUCCESS", "cookie2=next; Path=/; Secure; Priority=Low",
                       "unb=different; Path=/; Priority=High"),
    ]
    client = api.CainiaoClient(session, original)
    with pytest.raises(api.CainiaoResponseError):
        asyncio.run(client.async_validate())
    assert asyncio.run(client.async_validate()).cookie == original
    with pytest.raises(api.CainiaoAuthError):
        asyncio.run(client.async_validate())
    assert client.cookie_header == original


def test_list_fields_reach_card_without_detail_lookup(client):
    parcel = client._parse_package({
        "mailNo": "TEST1000001",
        "partnerName": "中通快递", "partnerCode": "ZTO",
        "logisticsStatus": "SIGN", "logisticsStatusDesc": "已签收",
        "signedDate": "2026-11-22 19:27:36",
        "logisticsGmtModified": "2026-11-22 19:28:09",
        "lastLogisticDetail": "收件人已签收",
    }, "test")
    row = parcel.as_dict()
    assert (row["carrier"], row["carrier_code"]) == ("中通快递", "ZTO")
    assert row["canonical_status"] == "delivered"
    assert row["latest_event"] == "收件人已签收"
    assert row["signed_time"] == "2026-11-22T19:27:36+08:00"
    assert row["latest_time"] == "2026-11-22T19:28:09+08:00"
    assert row["latest_time"] != row["last_seen_at"]


def test_platform_map_and_date_are_reduced_to_city_and_eta(client):
    parcel = client._parse_package({"mailNo":"TEST1000001", "packageDyn": {
        "packageDynInfo": {"expectTimeDesc": "预计明天送到"}}}, "test")
    assert parcel.estimated_delivery == "预计明天送到"
    data = {"mailNo":"TEST1000001", "detailList":[
        {"time":"2026-12-14 08:30:00", "desc":"已到达", "cityName":"镇江市", "address":"PRIVATE"}
    ], "extPackageAttr":{
        "TRACE_SERVICE":{
            "START_TRACE_CODING":{"cityName":"合肥市", "traceLat":11.123456},
            "END_TRACE_CODING":{"cityName":"南京市", "traceLng":22.123456},
            "PAST_TRACE_CODING":[{"cityName":"合肥市"},{"cityName":"镇江市","nextNodePercent":0.35},
                                 {"cityName":"镇江市"},{"cityName":"南京路一号"}],
            "PREDICT_TRACE_CODING":[{"cityName":"扬州市","marker":{"title":"PRIVATE"}}],
        },
        "TEMPORALITY_SERVICE":[{"isShow":False,"desc":"预计今天送达"},{
            "date":"2026-12-15 23:59:59", "desc":"预计明天送达",
            "properties":{"PREDICT_NEXT_POINT_CALENDAR":1797274800000, "PREDICT_NEXT_POINT_PROB":0.45,
                          "PREDICT_PROB_OUTPUT":1, "PREDICT_EVERY_DAY_PROB_DISTRIBUTION":{
                              "20261215":"0.903","20261216":"0.097"},
                          "FULFIL_EXPECT_PREDICT":[{"facilityName":"PRIVATE"}]},
        }],
    }}
    result = client._parse_detail({"data":{"result":[data]}})
    client._apply_detail(parcel, result)
    row = parcel.as_dict()
    assert row["route_cities"] == ["合肥市","镇江市"]
    assert row["predicted_cities"] == ["扬州市"]
    assert row["origin_city"] == "合肥市" and row["destination_city"] == "南京市"
    assert row["estimated_delivery"] == "预计12月15日送达 · 当日概率约90.3%"
    assert row["next_station_eta"].endswith("+08:00")
    assert row["timeline"][0]["location"] == "镇江市"
    assert all(key not in json.dumps(row) for key in ("PRIVATE","11.123456","22.123456","0.35","0.45"))
    second = client._parse_package({"mailNo":"TEST1000002"}, "test")
    client._apply_detail(second, result)
    assert not second.timeline and not second.route_cities and not second.estimated_delivery
    same = client._parse_package({"mailNo":"TEST1000001"}, "test")
    client._apply_detail(same, result, cached=True)
    assert same.route_cities == parcel.route_cities
    assert not same.estimated_delivery and not same.predicted_cities and not same.next_station_eta


@pytest.mark.parametrize("distribution", [
    None, {}, {"20261215": "1"}, {"20261214":"0.7","20261216":"0.3"},
    {"20261215":"0.7"}, {"20261215":"85%"}, {"20261215":"nan"},
])
def test_map_never_converts_progress_or_next_stop_to_delivery_odds(client, distribution):
    service = {"date":"2026-12-15 23:59:59","desc":"预计明天送达",
               "properties":{"PREDICT_NEXT_POINT_PROB":0.95,"PREDICT_PROB_OUTPUT":1,
                             "PREDICT_EVERY_DAY_PROB_DISTRIBUTION":distribution}}
    response = client._parse_detail({"data":{"extPackageAttr":{"TEMPORALITY_SERVICE":service}}})
    assert response["estimated_delivery"] == "预计12月15日送达"


def test_next_hop_is_not_delivery(client):
    result = client._parse_detail({"data":{"time_forecast":{"time_forecast_desc":"预计明天到达下一站"}}})
    assert result["next_station_eta"] and not result["estimated_delivery"]
    result = client._parse_detail({"data":{"receiverCity":"某某路小区","predictInfo":{"eta":"明天联系00000000000"}}})
    assert not result["destination_city"] and not result["estimated_delivery"]
def test_consign_with_no_trace_is_not_a_signature(client):
    parcel = client._parse_package({
        "mailNo": "TEST1000002", "logisticsStatus": "CONSIGN",
        "logisticsStatusDesc": "点击查看最新状态", "structureLogisticDetail": "暂无物流信息",
        "signedDate": "0", "deliveryDate": "2026-11-22 19:20:00",
    }, "test")
    assert parcel.canonical_status.value == "unknown"
    assert parcel.latest_event == "暂无物流信息"
    assert not parcel.signed_time


def test_detail_reads_matching_company_and_only_signature_event_time(client):
    result = client._parse_detail({"data": {"result": [{
        "mailNo": "TEST1000001",
        "companyList": [
            {"mailNo": "TEST1000002", "companyName": "另一承运商"},
            {"mailNo": "TEST1000001", "companyName": "圆通速递", "brandCode": "YTO"},
        ],
        "status": {"statusCode": "SIGN", "statusDesc": "已签收"},
        "detailList": [
            {"status": "SIGN", "time": "2026-11-22T11:30:01Z"},
            {"status": "CONSIGN", "time": "2026-11-21 13:00:00"},
            {"statusDesc": "交易完成", "time": "2026-11-23 15:00:00"},
        ],
    }]}})
    assert result["carrier"] == "圆通速递" and result["carrier_code"] == "YTO"
    assert result["signed_time"] == "2026-11-22T19:30:01+08:00"
    assert result["raw_status"] == result["timeline"][0].text == "已签收"
    assert result["timeline"][1].text == "已发货"


def test_old_cached_transport_does_not_replace_new_signature(client):
    parcel = client._parse_package({
        "mailNo": "TEST1000001", "status": "SIGN", "signedDate": "2026-11-22 19:27:36",
    }, "test")
    trace = client._parse_detail({"data": {"detailList": [
        {"time": "2026-11-22 12:00:00", "status": "DELIVERING", "tpName": "申通快递"},
    ]}})
    client._apply_detail(parcel, trace, cached=True)
    assert parcel.latest_event == "已签收"
    assert parcel.carrier == "申通快递"
    assert parcel.latest_time == parcel.signed_time


def test_snapshot_keeps_old_and_recent_deliveries(client, monkeypatch):
    now = datetime.now(timezone(timedelta(hours=8)))
    rows = [
        {
            "mailNo": f"TEST100000{idx}", "logisticsStatus": "SIGN",
            "signedDate": (now - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S"),
            "logisticsGmtModified": now.isoformat(),
        }
        for idx, hours in enumerate([23, 24 * 365])
    ]

    async def fake_list(api, data):
        return {"data": {"packages": rows}}

    monkeypatch.setattr(client, "_async_call", fake_list)
    snapshot = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
    assert [p.tracking_number for p in snapshot.parcels] == ["TEST1000000", "TEST1000001"]
    assert snapshot.counts["completed"] == 2
    assert all(p.signed_time.endswith("+08:00") for p in snapshot.parcels)


@pytest.mark.parametrize("later", [[], None, [{"mailNo": "TEST1000001"}]])
def test_partial_following_page_is_reported(client, monkeypatch, later):
    responses = iter([[{"mailNo": "TEST1000001"}], later])

    async def fake_list(*args, **kwargs):
        return {"data": {"packages": next(responses), "totalPage": 2}}

    monkeypatch.setattr(client, "_async_call", fake_list)
    snapshot = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
    assert len(snapshot.parcels) == 1
    assert snapshot.partial and snapshot.warning


def test_bad_page_does_not_erase_all_parcels(client, monkeypatch):
    async def fake_list(*args, **kwargs):
        return {"data": {"packages": [{"invalid": "no waybill"}]}}

    monkeypatch.setattr(client, "_async_call", fake_list)
    api = importlib.import_module(type(client).__module__)
    with pytest.raises(api.CainiaoResponseError):
        asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))


def test_taobao_station_collection_counts_with_stale_codes(qr_login, monkeypatch):
    providers = importlib.import_module(f"{qr_login.__package__}.providers")
    tb = providers.TaobaoClient(None, {"cookie": "unb=demo"})
    messages = [
        "您已取件", "菜鸟驿站取件完成", "包裹已被取走",
        "[自提点]已签收，签收人凭取货码", "包裹已签收！（凭取件码）",
        "[自提点]已签收，签收人凭取货码签收。",
        "驿站代签收，请取件",
    ]
    rows = [{
        "mailNo": f"SAMPLE80000{i}", "logisticsStatusDesc": "待取件",
        "lastLogisticDetail": msg, "packageStation": {"authCode": "EXAMPLE"},
        "logisticsGmtModified": "2025-04-15 10:00:00",
    } for i, msg in enumerate(messages)]

    async def fake_list(*args, **kwargs):
        return {"data": {"packages": rows}}

    monkeypatch.setattr(tb._cainiao, "_async_call", fake_list)
    snapshot = asyncio.run(tb.async_fetch_snapshot("demo", detail_limit=0))
    assert snapshot.counts["ready_for_pickup"] == 1
    assert snapshot.counts["picked_up"] == snapshot.counts["completed"] == 6
    assert snapshot.parcels[-1].canonical_status.value == "ready_for_pickup"
    assert snapshot.parcels[-1].as_dict()["pickup_code"] == "EXAMPLE"
    assert all(not p.as_dict()["pickup_code"] for p in snapshot.parcels[:-1])


@pytest.mark.parametrize("cached", [False, True])
@pytest.mark.parametrize("time", ["", "2025-04-15 11:00:00"])
def test_station_detail_does_not_undo_later_recipient_pickup(client, cached, time):
    parcel = client._parse_package({
        "mailNo": "SAMPLE800000", "logisticsStatusDesc": "已签收",
        "signedDate": "2025-04-15 09:00:00",
        "lastLogisticDetail": "收件人已取件", "logisticsGmtModified": "2025-04-15 13:00:00",
    }, "demo")
    detail = client._parse_detail({"data": {"statusDesc": "待取件", "detailList": [
        {"time": time, "desc": "包裹已由驿站代签收"},
    ]}})
    client._apply_detail(parcel, detail, cached=cached)
    assert parcel.canonical_status.value == "picked_up"
    assert parcel.latest_event == "收件人已取件"
    assert parcel.latest_time == "2025-04-15T13:00:00+08:00"


def _pending(trade="SYNTHETIC-ORDER-1"):
    return {
        "tradeId": trade,
        "orderCode": "ORDER-CODE",
        "logisticsStatus": "CREATE",
        "logisticsStatusDesc": "已下单",
        "pkgSourceDesc": "淘宝",
        "packageItem": [{"itemPic": "i2/99/demo.jpg", "itemTitle": "模拟订单"}],
        "guoguoBizPackInfoList": [{"orderCreateTime": "2026-12-12 18:30:00"}],
        "receiverName": "PRIVATE",
        "receiverTel": "PRIVATE",
    }


@pytest.mark.parametrize("taobao", [False, True])
def test_pending_orders_without_waybills_are_not_parcels(client, monkeypatch, taobao):
    provider = client
    if taobao:
        providers = importlib.import_module(
            type(client).__module__.rsplit(".", 1)[0] + ".providers"
        )
        provider = providers.TaobaoClient(None, {"cookie": "unb=demo"})
        client = provider._cainiao
    pages = [
        [_pending(), _pending()],
        [{"mailNo": "TEST99999999", "tradeId": "shipped", "logisticsStatusDesc": "运输中"}],
    ]

    async def feed(api, params):
        return {"data": {"packages": pages[params["currentPage"] - 1], "totalPage": len(pages)}}

    monkeypatch.setattr(client, "_async_call", feed)
    result = asyncio.run(provider.async_fetch_snapshot("demo", detail_limit=0))
    assert not result.partial and result.counts["total"] == result.counts["in_transit"] == 1
    assert result.order_summary["without_tracking"] == 1
    (order,) = result.untracked_orders
    assert order["title"] == "模拟订单" and order["status"] == "已下单"
    assert order["date"] == "2026-12-12T18:30:00+08:00"
    assert order["image_url"].endswith("/i2/99/demo.jpg")
    assert "PRIVATE" not in json.dumps(order) and "SYNTHETIC" not in json.dumps(order)
    pages[1][0]["tradeId"] = _pending()["tradeId"]
    shipped = asyncio.run(provider.async_fetch_snapshot("demo", detail_limit=0))
    assert shipped.counts["total"] == 1 and not shipped.untracked_orders
    assert shipped.parcels[0].order_key == order["order_key"]
    assert "order_key" not in shipped.parcels[0].as_dict()


@pytest.mark.parametrize("packages, pages", [([], 3), ([None, "bad"], 1), ([], 1)])
def test_real_empty_feed_vs_invalid_first_page(client, packages, pages):
    api = importlib.import_module(client.__class__.__module__)
    client._async_call = AsyncMock(return_value={"data": {"packages": packages, "totalPage": pages}})
    if not packages and pages == 1:
        assert asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0)).counts["total"] == 0
    else:
        with pytest.raises(api.CainiaoResponseError):
            asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))


def test_only_pending_orders_no_tracking_requests(client, monkeypatch):
    order = _pending()
    order["mailNo"] = order["tradeId"]
    api = AsyncMock(return_value={"data": {"packages": [order]}})
    monkeypatch.setattr(client, "_async_call", api)
    snapshot = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=12))
    assert api.await_count == 1
    assert not snapshot.partial and snapshot.counts["total"] == 0
    assert len(snapshot.untracked_orders) == 1


@pytest.mark.parametrize(
    "status", ["已取消", "交易关闭", "已退款", "待付款", "已签收", "运输中", ""]
)
def test_not_every_missing_waybill_is_a_pending_order(client, status):
    order = {**_pending(), "logisticsStatus": "", "logisticsStatusDesc": status}
    assert client._pending_order(order) is None


def test_supplement_only_returns_shipping_fields_for_matching_waybill(client, monkeypatch):
    response = {"mail_no": "SAMPLE12345", "carrier": "Courier", "timeline": [],
                "pickup_code": "PRIVATE", "image_url": "PRIVATE", "raw_status": "PRIVATE"}
    monkeypatch.setattr(client, "_async_detail", AsyncMock(return_value=response))
    assert asyncio.run(client.async_shipping_detail("WRONG12345")) == {}
    detail = asyncio.run(client.async_shipping_detail("SAMPLE12345"))
    assert set(detail) == {"carrier", "carrier_code", "timeline"}
    assert "PRIVATE" not in json.dumps(detail)


def test_receiver_markers_stay_local_across_pages_and_are_not_reused(client):
    def shipment(i, kind, tel="same", label="甲**甲", bound=True):
        return {
            "mailNo": f"TEST{i:08}", "type": kind,
            "featureObj": {"binding": 1, "bindingType": "0"} if bound else {},
            "receiverName": label, "encryReceiverTel": tel,
        }

    def page(*rows):
        return {"data": {"packages": list(rows), "totalPage": 2}}

    client._async_call = AsyncMock(side_effect=[
        page(shipment(1, 2), shipment(2, 2, label="乙**乙"), shipment(3, 2, tel="other")),
        page(shipment(4, 3, bound=False), shipment(5, 3, bound=False), shipment(6, 4, bound=False)),
    ])
    snap = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
    assert [p.account_scope for p in snap.parcels] == [
        "direct", "linked", "linked", "direct", "direct", "uncertain"
    ]
    assert snap.counts["total"] == 3
    assert all("same" not in str(p.as_dict()) for p in snap.parcels)
    client._async_call = AsyncMock(return_value={"data": {"packages": [
        shipment(1, 2), shipment(7, 2, tel="", label=""), shipment(8, 3, tel="", label="", bound=False),
    ]}})
    fresh = asyncio.run(client.async_fetch_snapshot("test", detail_limit=0))
    assert [p.account_scope for p in fresh.parcels] == ["linked", "linked", "direct"]



@pytest.mark.parametrize("key", ["pickupCode", "pickUpCode", "stationOrderPickUpCode", "pickup_code"])
def test_code_after_placeholder_and_no_account_auth_value(client, key):
    raw = {"mailNo": "SAMPLE123456", "packageStation": {"authCode": "NEED_SMS", "showPickupCode": True},
           "authCode": "not-a-parcel-field", "feature": {key: "B-4-2233"}}
    parcel = client._parse_package(raw, "example")
    assert parcel.as_dict()["pickup_code"] == "B-4-2233"
    assert not parcel.as_dict(include_sensitive=False)["pickup_code"]
    raw["feature"][key] = "****"
    assert not client._parse_package(raw, "example").pickup_code


def test_pickup_detail_binds_to_waybill_and_does_not_reuse_hidden_or_cached_code(client):
    waybill = "SAMPLE123456"
    raw = {"mailNo": waybill, "lastLogisticDetail": "已放入驿站，等待取件"}
    parcel = client._parse_package(raw, "demo")
    payload = {"data": {"result": [
        {"mailNo": "OTHER999999", "pickupCode": "OTHER"},
        {"mailNo": waybill, "package_station": {"pickup_code": "A-923", "point_name": "测试站"}},
    ]}}
    detail = client._parse_detail(payload, waybill)
    assert client._parse_detail(payload, "MISSING123") == {}
    client._apply_detail(parcel, detail, cached=True)
    assert not parcel.pickup_code
    client._apply_detail(parcel, detail)
    assert parcel.as_dict()["pickup_code"] == "A-923" and parcel.pickup_station == "测试站"
    hidden = client._parse_package({**raw, "showPickupCode": False}, "demo")
    client._apply_detail(hidden, detail)
    assert not hidden.pickup_code
    other = client._parse_package({**raw, "mailNo": "OTHER999999"}, "demo")
    client._apply_detail(other, detail)
    assert not other.pickup_code
    client._async_detail = AsyncMock(return_value=detail)
    assert "pickup_code" not in asyncio.run(client.async_shipping_detail(waybill))


def test_station_channel_final_receipt_after_pickup_notification(client):
    message = "【驿站】包裹已签收！如有问题请联系示例站，您的快递已经妥投。"
    parcel = client._parse_package({
        "mailNo":"DEMO12345678", "logisticsStatus":"SIGN", "lastLogisticDetail":message,
        "signedDate":"2026-11-03 16:22:00", "packageStation":{"pointName":"示例驿站"},
    }, "demo")
    assert parcel.canonical_status.value == "delivered"
    parcel = client._parse_package({"mailNo":"DEMO12345678","logisticsStatusDesc":"待取件",
                                    "statusTime":"2026-11-02 09:00:00"}, "demo")
    detail = client._parse_detail({"data":{"mailNo":"DEMO12345678","detailList":[
        {"time":"2026-11-02 09:00:00","desc":"已到达驿站，请及时取件"},
        {"time":"2026-11-03 16:22:00","desc":message},
    ]}})
    client._apply_detail(parcel,detail)
    assert parcel.canonical_status.value == "delivered" and parcel.signed_time


@pytest.mark.parametrize("message", [
    "【驿站】包裹已签收，请凭取件码领取",
    "【驿站】包裹已签收，您的快递已妥投至代收点，待取件",
    "【驿站】包裹已签收，请及时领取，您的快递已经妥投",
    "【驿站】包裹已签收，快件未妥投",
])
def test_station_channel_does_not_finish_on_station_acceptance(client, message):
    parcel = client._parse_package({"mailNo":"DEMO12345678", "logisticsStatusDesc":"待取件",
                                    "lastLogisticDetail":message}, "demo")
    assert parcel.canonical_status.value == "ready_for_pickup"


def test_station_ticket_has_its_own_display_flag(client):
    raw = {"mailNo": "TEST123456", "showPickupCode": False, "pickupCode": "GENERIC",
           "lastLogisticDetail": "已到驿站，请及时取件",
           "packageStation": {"authCode": "Z-12-333", "showAuthCode": True}}
    p = client._parse_package(raw, "demo")
    assert p.canonical_status.value == "ready_for_pickup"
    assert not p.pickup_withheld and p.as_dict()["pickup_code"] == "Z-12-333"
    allowed = dict(raw, showPickupCode=True)
    detail = client._parse_detail({"data": {"result": allowed}}, raw["mailNo"])
    assert detail["pickup_code"] == "Z-12-333"
    assert p.as_dict(include_sensitive=False)["pickup_code"] == ""
    client._apply_detail(p, {"mail_no": raw["mailNo"], "pickup_code": "OTHER"})
    assert p.as_dict()["pickup_code"] == "Z-12-333"
    p.latest_event = "您已取件"
    p.refresh_status()
    assert not p.as_dict()["pickup_code"]


@pytest.mark.parametrize("change", [
    {"showAuthCode": False}, {"showAuthCode": "false"}, {"showAuthCode": None},
    {"mailNo": "OTHER998877"}, {"showPickupCode": False}, {"authCode": "NEED_SMS"},
    {"authCode": "12***3"}, {"authCode": "TEST123456"}, {"authCode": "00000000000"},
    {"authCode": "请查看验证码"}, {"authCode": True},
])
def test_station_ticket_permission_is_narrow(client, change):
    raw = {"mailNo": "TEST123456", "lastLogisticDetail": "待取件，取件码：A-654",
           "showPickupCode": False, "pickupCode": "WRONG",
           "packageStation": {"authCode": "B-123", "showAuthCode": True, **change}}
    p = client._parse_package(raw, "demo")
    client._apply_detail(p, {"mail_no": raw["mailNo"], "pickup_code": "OTHER"})
    assert p.pickup_withheld and not p.pickup_code and not p.as_dict()["pickup_code"]


def test_denied_station_auth_does_not_leak_when_generic_flag_absent(client):
    raw = {"mailNo": "TEST123456", "lastLogisticDetail": "待取件",
           "packageStation": {"authCode": "B-123", "showAuthCode": False}}
    assert not client._parse_package(raw, "demo").as_dict()["pickup_code"]


@pytest.mark.parametrize("status", ["ACCEPT", "301", "SIGN", ""])
@pytest.mark.parametrize("ticket", ["", "A-24-123"])
def test_detail_status_is_never_a_pickup_ticket(client, ticket, status):
    tracking = "SAMPLE123456"
    message = "已放入驿站，请凭取货码领取"
    raw = {"mailNo": tracking, "lastLogisticDetail": message}
    parcel = client._parse_package(raw, "demo")
    product = {"mailNo": tracking, "detailList": [
        {"statusCode": "WAIT", "desc": message, "time": "2026-12-15 12:30:00"},
        {"statusCode": status, "desc": "揽收成功", "time": "2026-12-14 13:00:00"},
    ]}
    if ticket:
        product["packageStation"] = {"authCode": ticket, "showAuthCode": True}
    detail = client._parse_detail({"data": {"result": [product]}}, tracking)
    assert detail["timeline"][-1].status_code == status
    assert detail["pickup_code"] == ticket
    client._async_detail = AsyncMock(return_value=detail)
    assert asyncio.run(client.async_pickup_detail(parcel))[1] == ticket
    assert "pickup_code" not in asyncio.run(client.async_shipping_detail(tracking))
    client._apply_detail(parcel, detail)
    assert parcel.as_dict()["pickup_code"] == ticket


def test_hidden_detail_cannot_restore_ticket_via_trace(client):
    raw = {"mailNo": "TEST123456", "lastLogisticDetail": "包裹已到驿站，待取件"}
    parcel = client._parse_package(raw, "demo")
    item = {"mailNo": raw["mailNo"], "showPickupCode": False, "pickupCode": "A-111",
            "detailList": [{"desc": "包裹已到驿站，取件码：A-111", "time": "2026-12-15 09:00:00"}]}
    detail = client._parse_detail({"data": {"result": item}}, raw["mailNo"])
    client._async_detail = AsyncMock(return_value=detail)
    assert not asyncio.run(client.async_pickup_detail(parcel))[1]
    client._apply_detail(parcel, detail)
    assert not parcel.as_dict()["pickup_code"]


@pytest.mark.parametrize("variant", ["normal", "reverse", "brackets", "no_deposit", "same_time", "older",
                                     "instructions", "locker_agent", "newer_deposit", "no_date", "stale",
                                     "signed_only", "conflicting_time"])
def test_locker_final_scan_follows_a_distinct_deposit(client, variant):
    arrival = "【自提柜】您的包裹已存放至【示例智能柜】，如有取件码问题请联系站点。"
    final = "【自提柜】包裹已签收！如有问题请联系派件员，您的快递已经妥投，感谢使用。"
    morning, evening = "2026-10-01 09:00:00", "2026-10-01 18:30:00"
    accepted = variant in {"normal", "reverse", "brackets"}
    if variant == "brackets":
        final = final.replace("【自提柜】", "[快递柜] ")
    if variant == "instructions":
        final += "请凭取件码及时领取。"
    if variant == "locker_agent":
        final = final.replace("已经妥投", "已经妥投至快递柜")
    if variant == "signed_only":
        final = "【自提柜】包裹已签收！"
    first = {"time": evening if variant=="same_time" else morning, "desc":arrival}
    last = {"time": "" if variant=="no_date" else morning if variant=="older" else evening, "desc":final}
    traces = [last] if variant=="no_deposit" else [last,first]
    if variant=="reverse":
        traces.reverse()
    if variant in ("newer_deposit", "conflicting_time"):
        traces.append({"desc":arrival,"time":evening if variant=="conflicting_time" else "2026-10-01 19:00:00"})
    listed = "2026-10-01 19:00:00" if variant=="stale" else evening
    parcel = client._parse_package({"mailNo":"SAMPLE123456","logisticsStatusDesc":"待取件",
                                    "statusTime":listed,"signedDate":listed}, "demo")
    detail = client._parse_detail({"data":{"mailNo":"SAMPLE123456","detailList":traces}})
    result = client.confirmed_pickup(parcel,detail["timeline"])
    assert bool(result)==accepted
    client._apply_detail(parcel,detail)
    assert parcel.canonical_status.value == ("delivered" if accepted else "ready_for_pickup")
    if accepted:
        assert not parcel.as_dict()["pickup_code"] and parcel.signed_time==result.signed_time
        assert "18:30" in result.signed_time
        parcel.refresh_status()
        assert parcel.canonical_status.value=="delivered"


@pytest.mark.parametrize("stage", ["page", "detail"])
def test_token_failure_keeps_readable_list_without_more_detail_calls(client, stage):
    api = importlib.import_module(client.__class__.__module__)
    page = {"data":{"packages":[{"mailNo":"TEST1000001"},{"mailNo":"TEST1000002"}],
                    "totalPage":2 if stage=="page" else 1}}
    client._async_call = AsyncMock(side_effect=[page,api.CainiaoTokenError("private-data")])
    client._async_detail = AsyncMock(side_effect=api.CainiaoTokenError("private-data"))
    result = asyncio.run(client.async_fetch_snapshot("demo",detail_limit=5))
    assert result.partial and len(result.parcels)==2
    assert "令牌" in result.warning and "private-data" not in result.warning
    assert client._async_detail.await_count == (0 if stage=="page" else 1)


@pytest.mark.parametrize("exc", ["CainiaoSessionExpired", "CainiaoVerificationRequired", "CainiaoAuthError"])
def test_second_page_explicit_denial_stops_before_details(client, exc):
    api = importlib.import_module(client.__class__.__module__)
    error = getattr(api, exc)
    client._async_call = AsyncMock(side_effect=[
        {"data":{"packages":[{"mailNo":"TEST1000001"}],"totalPage":2}},error("denied")
    ])
    client._async_detail = AsyncMock(return_value={})
    with pytest.raises(error):
        asyncio.run(client.async_fetch_snapshot("demo",detail_limit=1))
    client._async_detail.assert_not_called()


def test_temporary_failure_then_successful_scheduled_refresh(qr_login):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    session.get.side_effect = [
        _list_response("FAIL_SYS_TOKEN_EXPIRED"),
        _list_response("SUCCESS", "_m_h5_tk=sample_200; Path=/; Secure"),
    ]
    original = "unb=demo; _m_h5_tk=sample_100"
    client = api.CainiaoClient(session, original)
    with pytest.raises(api.CainiaoTokenError):
        asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))
    assert session.get.call_count == 1 and client.cookie_header == original
    result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))
    assert not result.partial and session.get.call_count == 2
    assert client.credential_updates == {"cookie":"unb=demo; _m_h5_tk=sample_200"}


def test_second_page_rate_limit_does_not_trigger_more_requests(client):
    api = importlib.import_module(client.__class__.__module__)
    client._async_call = AsyncMock(side_effect=[
        {"data":{"packages":[{"mailNo":"TEST1000001"}],"totalPage":2}},api.CainiaoRateLimitError("limited")
    ])
    client._async_detail = AsyncMock(return_value={})
    result = asyncio.run(client.async_fetch_snapshot("demo", detail_limit=5))
    assert result.partial and len(result.parcels)==1 and "限流" in result.warning
    client._async_detail.assert_not_called()
    assert client.sync_stage == "page" and client.sync_issue == "limited"


@pytest.mark.parametrize("status, failure", [(429, "CainiaoRateLimitError"), (200, "CainiaoResponseError")])
def test_first_page_failure_is_classified_without_provider_text(qr_login, status, failure):
    api = importlib.import_module(f"{qr_login.__package__}.api")
    session = MagicMock()
    response = _list_response("PRIVATE_UNKNOWN_ERROR")
    response.__aenter__.return_value.status = status
    session.get.return_value = response
    client = api.CainiaoClient(session, "unb=demo; _m_h5_tk=sample_100")
    with pytest.raises(getattr(api, failure)) as exc:
        asyncio.run(client.async_fetch_snapshot("demo", detail_limit=0))
    assert "PRIVATE" not in str(exc.value) and session.get.call_count == 1
    assert client.sync_stage == "list"
