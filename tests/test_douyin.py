"""Native Douyin notification parsing and private per-account storage."""

import importlib
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from conftest import COMPONENT_ROOT


@pytest.fixture
def dy(monkeypatch):
    import sys

    package = ModuleType("guotrace_douyin_fixture")
    package.__path__ = [str(COMPONENT_ROOT)]
    monkeypatch.setitem(sys.modules, package.__name__, package)
    return importlib.import_module(package.__name__ + ".douyin")


def inbox(dy, who="alpha"):
    storage = AsyncMock()
    storage.async_load.return_value = {}

    def save(data):
        storage.async_load.return_value = data

    storage.async_save.side_effect = save
    return dy.DouyinInbox(who, storage)


@pytest.mark.parametrize("text", [
    "订单号：10000000", "取件码：1234\n取件码：7777", "手机号：12345678901",
    "取件码：1234567890", "取件码：1234\nCookie: private", "取件码：1234\n" + "x"*1800,
    "动态口令：1234", "取件码：1234，验证码：4567", "运单号：123*****",
    "取件码：1234 ，取货码：2233", "取件码：A-B", "运单号：DEMO123456\n运单号：DEMO123456",
])
def test_ignore_credentials_ambiguous_and_incomplete(dy, text):
    with pytest.raises(ValueError):
        dy.parse_notice(text, "example")


def test_copy_notice_extracts_code_and_station(dy):
    row = dy.parse_notice("中通快递，您的包裹已放入北门驿站，取件码：B-16-009。电话 13900000000", "a")
    assert row["code"] == "B-16-009" and row["station"] == "北门驿站"
    assert row["state"] == "ready_for_pickup" and row["carrier"] == "中通快递"
    assert "13900000000" not in str(row)


def test_notification_origin(dy):
    def event(**attrs):
        return SimpleNamespace(state="取件码：5678", attributes=attrs)
    assert not dy.notification_text(event(package="unrelated"))
    assert not dy.notification_text(event(restored=True))
    assert dy.notification_text(event(package="com.ss.android.ugc.aweme")) == "取件码：5678"
    assert dy.notification_text(event(**{"android.bigText":"取货码：1234"})) == "取货码：1234"


@pytest.mark.asyncio
async def test_batch_atomicity_and_account_isolation(dy):
    one, two = inbox(dy), inbox(dy, "beta")
    message = "商品：书本\n取件码：1234\n\n商品：鲜花\n取件码：1234"
    first = await one.receive({"text": message}, "A", manual=True)
    second = await two.receive({"text": message}, "B", manual=True)
    assert first.counts["ready_for_pickup"] == 2
    assert len({p.parcel_id for p in first.parcels + second.parcels}) == 4
    assert all(not p.tracking_number for p in first.parcels)
    for invalid in [message + "\n\nbad", message + "\n\n" + message]:
        with pytest.raises(ValueError):
            await one.receive({"text": invalid}, "A", manual=True)
    assert (await dy.DouyinInbox("alpha", one.store).read("A")) == first
    one.store.async_save.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_notification_and_local_pickup(dy):
    client = inbox(dy)
    message = {"text": "运单号：SF00000012，已放入东门驿站，取件码：A-1234"}
    first = await client.receive(message, "A")
    assert first.counts["ready_for_pickup"] == 1
    assert first == await client.receive(message, "A")
    client.store.async_save.assert_awaited_once()
    marked = await client.receive({"parcel_id": first.parcels[0].parcel_id}, "A", manual=True)
    assert marked.counts["completed"] == 1 and not marked.parcels[0].pickup_code
    assert marked == await client.receive(message, "A")
    with pytest.raises(ValueError):
        await client.receive({"parcel_id": "x"}, "A", manual=True)


@pytest.mark.asyncio
async def test_clear_only_manual_records(dy):
    client = inbox(dy)
    await client.receive({"text": "取件码：8888"}, "A")
    first = await client.receive({"text": "运单号：YT12345678\n状态：运输中"}, "A", manual=True)
    assert first.counts["in_transit"] == 1
    updated = await client.receive({"text": "运单号：YT12345678\n状态：已取件"}, "A", manual=True)
    assert updated.counts["completed"] == 1 and updated.counts["total"] == 2
    remaining = await client.receive({"clear": True}, "A", manual=True)
    assert remaining.counts["ready_for_pickup"] == remaining.counts["total"] == 1
