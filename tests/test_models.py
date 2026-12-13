"""Regression tests for lifecycle normalization and summary counts."""

from __future__ import annotations

from types import ModuleType

import pytest


@pytest.mark.parametrize(
    ("raw_status", "latest_event", "pickup_code", "pickup_station", "expected"),
    [
        # A stale code must never override a newer terminal status.
        ("已签收", "", "A-1234", "菜鸟驿站", "delivered"),
        # A station signing on behalf of the recipient is still awaiting pickup.
        ("驿站代签收", "", "", "菜鸟驿站", "ready_for_pickup"),
        # Courier/shop collection is the start of transit, not recipient completion.
        ("快递员已取件", "", "", "", "in_transit"),
        ("商家已取件", "", "", "", "in_transit"),
        # Explicit recipient collection is a completed lifecycle.
        ("", "用户取件成功", "A-1234", "菜鸟驿站", "picked_up"),
        ("已取件", "驿站代签收", "A-1234", "菜鸟驿站", "picked_up"),
        ("待取件", "您已在菜鸟驿站完成取件", "", "", "picked_up"),
        ("待取件", "包裹已被领取", "", "", "picked_up"),
        ("待取件", "[自提点]已签收，签收人凭取货码", "DEMO", "", "picked_up"),
        ("待取件", "[自提点]已签收，签收人凭取货码签收。感谢使用快递服务。", "DEMO", "", "picked_up"),
        ("待取件", "已签收，签收人：凭取件码签收", "DEMO", "", "picked_up"),
        ("待取件", "自提点已签收，签收人凭取货码签收后方可离开", "", "", "ready_for_pickup"),
        ("待取件", "驿站已签收，请签收人凭取件码签收。", "", "", "ready_for_pickup"),
        ("待取件", "若已签收，签收人凭取货码签收。", "", "", "ready_for_pickup"),
        ("待取件", "包裹已签收！（凭取件码）如有问题请联系站点", "DEMO", "", "picked_up"),
        ("SIGN", "【驿站】已签收，签收人：凭取件码。", "", "", "picked_up"),
        ("待取件", "快件已签收! (凭取货码)", "", "", "picked_up"),
        ("待取件", "驿站已签收，请凭取件码来取", "", "", "ready_for_pickup"),
        ("待取件", "驿站已签收，签收人凭取货码领取", "", "", "ready_for_pickup"),
        ("待取件", "驿站代签收（凭取件码）", "", "", "ready_for_pickup"),
        ("待取件", "自提点已签收（凭取件码），请尽快取件", "", "", "ready_for_pickup"),
        ("待取件", "如果已签收（凭取件码），请忽略本消息", "", "", "ready_for_pickup"),
        ("待取件", "请凭取货码签收", "", "", "ready_for_pickup"),
        ("待取件", "未完成取件", "", "", "ready_for_pickup"),
        ("待取件", "请在今天完成取件", "", "", "ready_for_pickup"),
        ("待取件", "等待收件人取件", "", "", "ready_for_pickup"),
        ("待取件", "请本人取件", "", "", "ready_for_pickup"),
        ("待取件", "用户取件失败", "", "", "ready_for_pickup"),
        ("待取件", "如果您已取件，请忽略此消息", "", "", "ready_for_pickup"),
        ("待取件", "等待用户取件完成", "", "", "ready_for_pickup"),
        ("待取件", "取件完成后请关门", "", "", "ready_for_pickup"),
        ("待取件", "驿站代签收，您已取件", "", "", "picked_up"),
        ("待取件", "菜鸟驿站完成取件", "", "", "picked_up"),
        ("待取件", "超时未取件，已由快递员取走", "", "", "ready_for_pickup"),
        ("快递员完成取件", "", "", "", "in_transit"),
        # A pending-pickup status remains valid even when no code is exposed.
        ("待取件", "", "", "", "ready_for_pickup"),
        ("已入柜", "", "", "快递柜", "ready_for_pickup"),
        ("派送中", "", "", "", "out_for_delivery"),
        ("待发货", "", "", "", "pending_shipment"),
        ("包裹正在退回寄件人", "", "", "", "returned"),
        ("物流异常", "", "", "", "exception"),
        ("SIGN", "", "", "", "delivered"),
        ("", "SIGNED", "", "", "delivered"),
        ("CONSIGN", "暂无物流信息", "", "", "unknown"),
        ("ASSIGN", "", "", "", "unknown"),
        ("UNDELIVERED", "", "", "", "unknown"),
        ("NEW_PROVIDER_STATE", "", "", "", "unknown"),
    ],
)
def test_normalize_status_regressions(
    models: ModuleType,
    raw_status: str,
    latest_event: str,
    pickup_code: str,
    pickup_station: str,
    expected: str,
) -> None:
    result = models.normalize_status(raw_status, latest_event, pickup_code, pickup_station)
    assert result.value == expected


def test_personal_signature_wins_over_station_and_code(models: ModuleType) -> None:
    result = models.normalize_status(
        "已送达驿站",
        "收件人已签收",
        "A-1234",
        "菜鸟驿站",
    )
    assert result.value == "delivered"


def test_newest_event_uses_timestamps_not_provider_array_order(models: ModuleType) -> None:
    events = [
        models.TrackingEvent(time="2026-12-05 09:00:00", text="派送中"),
        models.TrackingEvent(time="2026-12-03 08:00:00", text="已揽收"),
        models.TrackingEvent(time="2026-12-06 10:30:00", text="已送达"),
    ]
    assert models.newest_event(events).text == "已送达"
    assert models.newest_event(reversed(events)).text == "已送达"


def test_counts_are_mutually_exclusive_and_derived_from_details(models: ModuleType) -> None:
    statuses = [
        "pending_shipment",
        "in_transit",
        "out_for_delivery",
        "ready_for_pickup",
        "delivered",
        "picked_up",
        "returned",
        "exception",
        "cancelled",
        "unknown",
    ]
    counts = models.count_statuses([{"canonical_status": value} for value in statuses])

    assert counts["total"] == 10
    assert counts["active"] == 4
    assert counts["completed"] == 2
    assert counts["exception"] == 3
    assert counts["in_transit"] == 1
    assert counts["ready_for_pickup"] == 1
    assert counts["unknown"] == 1


def test_tracking_number_mask_never_returns_full_value(models: ModuleType) -> None:
    tracking = "YT1234567890123"
    masked = models.mask_tracking_number(tracking)
    assert masked != tracking
    assert masked.startswith("YT1")
    assert masked.endswith("123")
    assert "456789" not in masked
