"""Exercise HA entry lifecycle and WebSocket boundaries with synthetic data."""

import asyncio
import json
import sys
from dataclasses import replace
from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def runtime(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "custom_components" / "guotrace"
    package = ModuleType("guotrace_runtime_test")
    package.__path__ = [str(root)]
    package.__package__ = package.__name__
    api = SimpleNamespace(websocket_command=lambda _: lambda fn: fn, async_response=lambda fn: fn)
    entries = SimpleNamespace(ConfigEntry=object, OptionsFlowWithReload=object)
    sessions = MagicMock()

    class Coordinator:
        def __class_getitem__(cls, _):
            return cls

        def __init__(self, hass, *args, **kwargs):
            self.hass = hass
            self.data = None
            self.last_update_success = True
            self.remove_listener = MagicMock()

        def async_add_listener(self, listener):
            self.listener = listener
            return self.remove_listener

        async def async_config_entry_first_refresh(self):
            self.data = await self._async_update_data()

    deps = {
        package.__name__: package,
        f"{package.__name__}.frontend": MagicMock(),
        "voluptuous": MagicMock(),
        "homeassistant": SimpleNamespace(config_entries=entries),
        "homeassistant.config_entries": entries,
        "homeassistant.components": SimpleNamespace(websocket_api=api),
        "homeassistant.core": SimpleNamespace(HomeAssistant=object),
        "homeassistant.exceptions": SimpleNamespace(
            ConfigEntryAuthFailed=PermissionError, HomeAssistantError=RuntimeError
        ),
        "homeassistant.helpers.aiohttp_client": sessions,
        "homeassistant.helpers.storage": SimpleNamespace(Store=MagicMock()),
        "homeassistant.helpers.update_coordinator": SimpleNamespace(
            DataUpdateCoordinator=Coordinator, UpdateFailed=RuntimeError
        ),
    }
    for key, value in deps.items():
        monkeypatch.setitem(sys.modules, key, value)
    try:
        init = root / "__init__.py"
        exec(compile(init.read_bytes(), str(init), "exec"), vars(package))
        package.diagnostics = import_module(f"{package.__name__}.diagnostics")
        package.sessions = sessions
        yield package
    finally:
        for name in list(sys.modules):
            if name.startswith(f"{package.__name__}."):
                del sys.modules[name]


def snapshot(runtime, account, status="in_transit"):
    models = runtime.models
    parcel = models.Parcel(
        account,
        "private name",
        "private-12345",
        title="private product",
        carrier="private carrier",
        image_url="https://private.example/item",
        canonical_status=models.ParcelStatus(status),
        pickup_code="private code",
    )
    return models.ParcelSnapshot(
        account,
        "private name",
        [parcel],
        "private time",
        warning="private message",
        untracked_orders=[{"title": "private order"}],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("modern", [False, True])
@pytest.mark.parametrize("platform", ["cainiao", "pdd", "jd"])
async def test_renewal_does_not_reload_or_leak_listeners(runtime, monkeypatch, modern, platform):
    if not modern:
        del runtime.config_entries.OptionsFlowWithReload
    unload, listeners = [], []
    entry = SimpleNamespace(
        entry_id="id",
        title="test",
        data={"platform": platform, "cookie": "old"},
        options={},
        async_on_unload=unload.append,
    )

    def listen(callback):
        listeners.append(callback)
        return lambda: listeners.remove(callback)

    def update(entry, data):
        entry.data = data

    entry.add_update_listener = listen
    config = SimpleNamespace(
        async_forward_entry_setups=AsyncMock(),
        async_reload=AsyncMock(),
        async_update_entry=MagicMock(side_effect=update),
        async_unload_platforms=AsyncMock(return_value=True),
    )
    hass = SimpleNamespace(config_entries=config, data={}, bus=MagicMock())
    client = SimpleNamespace(
        async_fetch_snapshot=AsyncMock(return_value=snapshot(runtime, "one")),
        credential_updates={"cookie": "renewed"},
    )
    monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: client)
    assert await runtime.async_setup_entry(hass, entry)
    coord = entry.runtime_data
    client.credential_updates = {"cookie": "next"}
    coord.data = await coord._async_update_data()
    assert entry.data["cookie"] == "next"
    assert len(listeners) == (0 if modern else 1)
    for listener in listeners:
        await listener(hass, entry)
    config.async_reload.assert_not_awaited()
    if not modern:
        entry.options = {"detail_limit": 9}
        await listeners[0](hass, entry)
        config.async_reload.assert_awaited_once_with("id")
    coord.last_update_success = False
    coord.listener()
    hass.bus.async_fire.assert_not_called()
    assert await runtime.async_unload_entry(hass, entry)
    for remove in unload:
        remove()
    assert not listeners
    coord.remove_listener.assert_called_once()
    runtime.sessions.async_get_clientsession.return_value.detach.assert_not_called()
    assert runtime.sessions.async_create_clientsession.return_value.detach.call_count == (
        platform in ("cainiao", "pdd", "jd")
    )


@pytest.mark.asyncio
async def test_diagnostics_never_return_provider_text(runtime):
    report = runtime.diagnostics.async_get_config_entry_diagnostics
    entry = SimpleNamespace(
        data={"platform": "private", "cookie": "private"},
        options={"detail_limit": "private"},
        version=2,
    )
    result = await report(None, entry)
    assert result["snapshot"] is None and "private" not in json.dumps(result)
    error = RuntimeError("private traceback")
    error.__cause__ = runtime.api.CainiaoRateLimitError("private provider error")
    entry.runtime_data = SimpleNamespace(
        data=snapshot(runtime, "private"), last_update_success=False, last_exception=error
    )
    result = await report(None, entry)
    assert "private" not in json.dumps(result)
    assert result["sync"] == {"success": False, "error": "rate_limit"}
    assert result["snapshot"]["with_image"] == result["snapshot"]["with_pickup_code"] == 1
    assert result["snapshot"]["counts"]["in_transit"] == 1


@pytest.mark.asyncio
async def test_summary_only_deduplicates_and_respects_entry_scope(runtime, monkeypatch):
    accounts = {
        key: SimpleNamespace(
            data=snapshot(runtime, key, status),
            last_update_success=True,
            async_refresh_from_card=AsyncMock(return_value=40),
        )
        for key, status in (("private1", "in_transit"), ("private2", "delivered"))
    }
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    connection = MagicMock()

    async def request(**kwargs):
        await runtime.websocket.websocket_packages(hass, connection, {"id": 1, **kwargs})
        return connection.send_result.call_args.args[1]

    full = await request()
    monkeypatch.setattr(
        runtime.models.Parcel,
        "as_dict",
        MagicMock(side_effect=AssertionError("unexpected details")),
    )
    data = await request(summary_only=True)
    assert "private" not in json.dumps(data)
    assert data["counts"] == full["counts"]
    assert data["counts"]["total"] == data["counts"]["completed"] == 1
    assert data["account_count"] == data["attention"] == 2
    data = await request(summary_only=True, entry_ids=["private1"], refresh=True)
    assert data["counts"]["in_transit"] == 1 and data["retry_after"] == 40
    accounts["private2"].async_refresh_from_card.assert_not_awaited()
    data = await request(summary_only=True, entry_ids=["missing"])
    assert data["account_count"] == 0 and data["attention"] == 1


@pytest.mark.asyncio
async def test_refresh_scope_independent_cooldowns_and_failure(runtime):
    accounts = {
        key: SimpleNamespace(
            data=snapshot(runtime, key),
            last_update_success=True,
            async_refresh_from_card=AsyncMock(return_value=0),
        )
        for key in ("a", "b", "outside")
    }
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    conn = MagicMock()
    msg = {"id": 1, "entry_ids": ["a", "b"], "refresh": True}
    await runtime.websocket.websocket_packages(hass, conn, {**msg, "refresh_entry_id": "a"})
    accounts["a"].async_refresh_from_card.assert_awaited_once()
    accounts["b"].async_refresh_from_card.assert_not_awaited()
    accounts["a"].async_refresh_from_card.return_value = 23
    await runtime.websocket.websocket_packages(hass, conn, msg)
    rows = conn.send_result.call_args.args[1]["accounts"]
    assert [(row["entry_id"], row["retry_after"]) for row in rows] == [("a", 23), ("b", 0)]
    accounts["b"].async_refresh_from_card.assert_awaited_once()
    accounts["b"].async_refresh_from_card.side_effect = RuntimeError("test error")
    await runtime.websocket.websocket_packages(hass, conn, msg)
    rows = conn.send_result.call_args.args[1]["accounts"]
    assert not rows[0]["stale"] and rows[1]["stale"]
    accounts["outside"].async_refresh_from_card.assert_not_awaited()


@pytest.mark.asyncio
async def test_shipment_events_follow_direct_visible_changes_without_private_data(runtime):
    changes = runtime.coordinator.ParcelChanges()
    parcel = snapshot(runtime, "one").parcels[0]
    parcel.latest_time = "2026-12-12T12:00:00+08:00"
    parcel.latest_event = "快递已发往 private-place"
    parcel.latest_location = "private address"
    model = runtime.models
    status = model.ParcelStatus
    def batch(*items, **kwargs):
        return model.ParcelSnapshot("one", "private name", list(items), "", **kwargs)
    assert not changes.compare(batch(parcel))
    assert not changes.compare(batch(replace(parcel, last_seen_at="later", title="other")))
    newer = replace(parcel, latest_time="2026-12-12T13:00:00+08:00", latest_event="快递已到达 private-place")
    assert not changes.compare(batch(newer, stale=True))
    assert changes.compare(batch(newer)) == [{
        "id":"gt_" + parcel.parcel_id, "change":"progress", "status":"in_transit", "milestone":"arrived",
    }]
    assert not changes.compare(batch(parcel))  # old snapshot
    assert not changes.compare(batch(newer))
    signed = replace(newer, canonical_status=status.DELIVERED)
    station = replace(newer, tracking_number="PRIVATE-2", canonical_status=status.READY_FOR_PICKUP,
                      pickup_station="private 驿站")
    hidden = replace(station, tracking_number="PRIVATE-3")
    linked = replace(station, tracking_number="PRIVATE-4", account_scope="linked")
    uncertain = replace(station, tracking_number="PRIVATE-5", account_scope="uncertain")
    historical = replace(signed, tracking_number="PRIVATE-6")
    data = batch(signed, station, hidden, linked, uncertain, historical)
    result = changes.compare(data, frozenset([runtime.visibility.shipment_key(hidden)]))
    assert [c["milestone"] for c in result] == ["delivered", "station"]
    assert [c["change"] for c in result] == ["status", "new"]
    assert "private" not in json.dumps(result).lower()
    assert not changes.compare(data)
    assert not changes.compare(batch())
    assert not changes.compare(data)
    assert not changes.compare(batch(replace(station, tracking_number="PRIVATE-7")),baseline=True)
    assert not changes.compare(batch(replace(station, tracking_number="PRIVATE-7")))


@pytest.mark.asyncio
async def test_equal_pickup_totals_emit_one_account_batch(runtime):
    model = runtime.models
    status = model.ParcelStatus
    hass = SimpleNamespace(bus=MagicMock(), data={runtime.DOMAIN:{}})
    coord = runtime.GuoTraceCoordinator(hass, SimpleNamespace(
        title="demo", entry_id="demo", data={"platform":"cainiao","cookie":"unb=demo"},
        options={}, async_on_unload=MagicMock(),
    ))
    coord.data = snapshot(runtime, "one", "ready_for_pickup")
    coord._emit_update_event()
    assert hass.bus.async_fire.call_count == 1
    before = coord.data.parcels[0]
    done = replace(before, canonical_status=status.PICKED_UP)
    waiting = replace(before, tracking_number="PRIVATE-NEW", pickup_station="自提快递柜")
    coord.data = replace(coord.data, parcels=[done,waiting])
    assert coord.data.counts["ready_for_pickup"] == 1
    coord._emit_update_event()
    event, payload = hass.bus.async_fire.call_args.args
    assert event == "guotrace_parcels_changed" and payload["entry_id"] == "demo"
    assert [c["milestone"] for c in payload["changes"]] == ["picked_up","locker"]
    assert set(payload) == {"entry_id","changes"}
    assert "private" not in json.dumps(payload).lower()
    coord._emit_update_event()
    assert hass.bus.async_fire.call_args.args[0] == "guotrace_updated"


@pytest.mark.asyncio
async def test_follow_scopes_survive_reload_and_filter_by_admin_entry_and_visibility(runtime):
    model = runtime.models
    domain = {runtime.DATA_COORDINATORS: {}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    ws = runtime.websocket
    hidden = domain[runtime.DATA_VISIBILITY] = SimpleNamespace(hidden=frozenset())
    follows = domain[runtime.DATA_FOLLOWS] = runtime.ParcelFollows(hass)
    store = follows._store
    store.async_save = AsyncMock()
    store.async_load = AsyncMock(side_effect=lambda: store.async_save.call_args.args[0])
    conn = MagicMock()
    conn.user.is_admin = True
    for entry in ("first", "second"):
        coord = runtime.GuoTraceCoordinator(hass, SimpleNamespace(
            title="demo", entry_id=entry, data={"platform":"cainiao","cookie":"unb=demo"},
            options={}, async_on_unload=MagicMock(),
        ))
        coord.data = snapshot(runtime, entry)
        domain[runtime.DATA_COORDINATORS][entry] = coord
    coord = domain[runtime.DATA_COORDINATORS]["first"]
    parcel = coord.data.parcels[0]
    coord._emit_update_event()
    other = domain[runtime.DATA_COORDINATORS]["second"].data.parcels[0]
    request = dict(id=1,entry_id="first",scope="parcel",parcel_id=parcel.parcel_id,action="follow")

    async def send(message, error=None):
        conn.reset_mock()
        await ws.websocket_follow(hass, conn, message)
        if error:
            assert conn.send_error.call_args.args[1] == error
            conn.send_result.assert_not_called()
            return None
        conn.send_error.assert_not_called()
        return conn.send_result.call_args.args[1]

    async def packages(**kwargs):
        await ws.websocket_packages(hass, conn, {"id": 1, **kwargs})
        return conn.send_result.call_args.args[1]

    account = dict(id=1,entry_id="first",scope="account",action="follow")
    conn.user.is_admin = False
    await send(request, "unauthorized")
    await send(account, "unauthorized")
    assert "follow" not in str(await packages())
    conn.user.is_admin = True
    assert "follow" not in str(await packages(summary_only=True))
    await send({**account, "parcel_id":parcel.parcel_id}, "invalid_format")
    await send({**request, "entry_id":"second"}, "missing")
    await send({**request, "parcel_id":""}, "missing")
    assert not follows.enabled("first")
    for scope in ("linked", "uncertain"):
        parcel.account_scope = scope
        await send(request, "missing")
    parcel.account_scope = "direct"
    hidden.hidden = frozenset([runtime.visibility.shipment_key(parcel)])
    await send(request, "missing")
    hidden.hidden = frozenset()
    store.async_save.assert_not_called()
    assert (await send(request))["followed"]
    assert (await send(request))["override"]
    store.async_save.assert_awaited_once()
    assert "private" not in str(store.async_save.call_args)
    assert not follows.enabled("second",other.parcel_id)
    links = (await packages())["packages"][0]["linked_accounts"]
    assert {link["entry_id"]:link["followed"] for link in links} == {"first":True,"second":False}
    assert not (await send({**request, "action":"unfollow"}))["followed"]
    assert (await send(account))["follow_all"]
    restored = domain[runtime.DATA_FOLLOWS] = runtime.ParcelFollows(hass)
    await restored.async_load()
    assert not restored.enabled("first",parcel.parcel_id)
    assert restored.enabled("first","new-shipment")
    assert not restored.enabled("second","new-shipment")
    assert all(c.args[0] != "guotrace_parcels_changed" for c in hass.bus.async_fire.call_args_list)
    next_parcel = replace(parcel,tracking_number="DEMO123456")
    coord.data = replace(coord.data, parcels=[
        replace(parcel,canonical_status=model.ParcelStatus.OUT_FOR_DELIVERY),next_parcel])
    coord._emit_update_event()
    changes = hass.bus.async_fire.call_args.args[1]["changes"]
    assert [row["followed"] for row in changes] == [False,True]
    assert "DEMO" not in str(changes)
    assert (await send({**request,"action":"reset"})) == {
        "followed":True,"parcel_id":parcel.parcel_id,"override":False}
    store.async_load = AsyncMock(return_value=None)
    await send({**account,"action":"unfollow"}, "save_failed")
    assert restored.enabled("first")


@pytest.mark.asyncio
async def test_private_notes_follow_the_waybill_but_never_the_shared_snapshot(runtime):
    coordinators = {
        entry: SimpleNamespace(data=snapshot(runtime, entry), last_update_success=True)
        for entry in ("one", "two")
    }
    domain = {runtime.DATA_COORDINATORS: coordinators}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    notes = domain[runtime.DATA_NOTES] = runtime.ParcelNotes(hass)
    store = notes._store
    store.async_save = AsyncMock()
    store.async_load = AsyncMock(side_effect=lambda: store.async_save.call_args.args[0])
    conn = MagicMock()
    conn.user.is_admin = False
    conn.user.id = "user-one"
    ws = runtime.websocket

    async def packages(**extra):
        await ws.websocket_packages(hass, conn, {"id": 1, **extra})
        return conn.send_result.call_args.args[1]

    parcel = coordinators["one"].data.parcels[0]
    msg = {"id": 2, "entry_id": "one", "parcel_id": parcel.parcel_id,
           "note": "  小礼物\n别拆  ", "note_revision": ""}
    await ws.websocket_set_note(hass, conn, msg)
    first = conn.send_result.call_args.args[1]
    assert first["note"] == "小礼物 别拆" and len(first["note_revision"]) == 64
    saved = store.async_save.call_args.args[0]
    assert "user-one" not in str(saved) and "private" not in str(saved)
    assert "note" not in parcel.as_dict()
    assert "note" not in str(await packages())
    assert "note" not in str(await packages(summary_only=True, include_notes=True))
    domain[runtime.DATA_NOTES] = runtime.ParcelNotes(hass)
    await domain[runtime.DATA_NOTES].async_load()
    for entries in (["one"], ["two"], ["one", "two"]):
        result = await packages(include_notes=True, entry_ids=entries)
        assert len(result["packages"]) == 1
        assert result["packages"][0]["note"] == first["note"]
        assert "note" not in str(result["accounts"])

    conn.user.id = "user-two"
    conn.user.is_admin = True
    assert (await packages(include_notes=True))["packages"][0]["note"] == ""
    await ws.websocket_set_note(hass, conn, {**msg, "note": "second"})
    conn.user.id = "user-one"
    assert "second" not in str(await packages(include_notes=True))
    await ws.websocket_set_note(hass, conn, {**msg, **first, "note": "new"})
    edited = conn.send_result.call_args.args[1]
    assert edited["note"] == "new"
    await ws.websocket_set_note(hass, conn, {**msg, **first, "note": "stale"})
    assert conn.send_error.call_args.args[1] == "note_conflict"
    assert (await packages(include_notes=True))["packages"][0]["note"] == "new"
    await ws.websocket_set_note(hass, conn, {**msg, **edited, "note": " "})
    assert conn.send_result.call_args.args[1] == {"note": "", "note_revision": "", "note_mode": "below"}
    assert list(store.async_save.call_args.args[0]["notes"].values()) == ["second"]
    hass.bus.async_fire.assert_not_called()


@pytest.mark.asyncio
async def test_note_title_mode_legacy_storage_conflict_and_privacy(runtime):
    parcel = snapshot(runtime, "one").parcels[0]
    duplicate = snapshot(runtime, "other").parcels[0]
    notes = runtime.ParcelNotes(SimpleNamespace())
    store = notes._store
    store.async_save = AsyncMock()
    store.async_load = AsyncMock(side_effect=lambda: store.async_save.call_args.args[0])
    initial = await notes.async_set("u", parcel, "生日礼物", "")
    # Feed the original string-only v0.8.19 layout into a fresh instance.
    legacy = {"notes": store.async_save.call_args.args[0]["notes"]}
    restored = runtime.ParcelNotes(SimpleNamespace())
    restored._store = MagicMock()
    restored._store.async_load = AsyncMock(return_value=legacy)
    await restored.async_load()
    assert restored.fields("u", parcel) == initial
    assert initial["note_mode"] == "below"
    restored._store = store
    new = await restored.async_set("u", parcel, initial["note"], initial["note_revision"], "replace")
    assert new["note_revision"] != initial["note_revision"]
    assert new["note_mode"] == "replace"
    assert await restored.async_set("u", parcel, "stale", initial["note_revision"], "below") is None
    await notes.async_load()
    assert notes.fields("u", duplicate) == new
    assert notes.fields("v", parcel)["note_mode"] == "below"
    assert notes.fields("u", replace(parcel, tracking_number="other-987"))["note_mode"] == "below"
    assert parcel.title == "private product"
    # Old clients can still edit without unexpectedly reverting the display.
    old_client = await notes.async_set("u", parcel, "改名", new["note_revision"])
    assert old_client["note_mode"] == "replace"
    restored_title = await notes.async_set("u", parcel, "改名", old_client["note_revision"], "below")
    assert restored_title["note_mode"] == "below" and restored_title["note"] == "改名"
    changed = await notes.async_set("u", parcel, "改名", restored_title["note_revision"], "replace")
    cleared = await notes.async_set("u", parcel, " ", changed["note_revision"], "replace")
    assert cleared == {"note": "", "note_revision": "", "note_mode": "below"}
    assert store.async_save.call_args.args[0] == {"notes": {}, "titles": []}


@pytest.mark.asyncio
async def test_note_guards_and_write_failures(runtime):
    coord = SimpleNamespace(data=snapshot(runtime, "a"), last_update_success=True)
    domain = {runtime.DATA_COORDINATORS: {"a": coord}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain})
    notes = domain[runtime.DATA_NOTES] = runtime.ParcelNotes(hass)
    store = notes._store
    store.async_save = AsyncMock()
    store.async_load = AsyncMock(return_value=None)
    conn = MagicMock()
    conn.user.id = "u"
    parcel = coord.data.parcels[0]
    msg = {"id": 1, "entry_id": "a", "parcel_id": parcel.parcel_id,
           "note": "secret", "note_revision": ""}

    async def rejected(code, **extra):
        conn.reset_mock()
        await runtime.websocket.websocket_set_note(hass, conn, {**msg, **extra})
        conn.send_result.assert_not_called()
        assert conn.send_error.call_args.args[1] == code
        assert "secret" not in str(conn.send_error.call_args)

    await rejected("missing", entry_id="other")
    await rejected("missing", parcel_id="not-real")
    await rejected("invalid_note", note="a" * 121)
    await rejected("invalid_note", note="a\x00b")
    await rejected("invalid_note", note_mode="not-a-mode")
    for tracking in ("", "123***456"):
        assert notes.fields("u", runtime.models.Parcel("a", "a", tracking)) == {}
    domain[runtime.DATA_VISIBILITY] = SimpleNamespace(hidden={runtime.visibility.shipment_key(parcel)})
    await rejected("missing")
    store.async_save.assert_not_called()
    domain.pop(runtime.DATA_VISIBILITY)
    await rejected("save_failed")
    store.async_save.side_effect = OSError("secret")
    await rejected("save_failed")
    assert not notes.fields("u", parcel)["note"]


@pytest.mark.asyncio
async def test_visibility_survives_reload_and_filters_duplicates_and_lookups(runtime):
    domain = {runtime.DATA_COORDINATORS: {}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    vis = runtime.visibility
    hidden = domain[vis.DATA_VISIBILITY] = vis.Visibility(hass)
    store = hidden._store
    store.async_save = AsyncMock()
    for key in ("one", "two"):
        domain[runtime.DATA_COORDINATORS][key] = SimpleNamespace(
            data=snapshot(runtime, key, "exception"),
            last_update_success=True,
            async_timeline=AsyncMock(),
        )
    conn = MagicMock()
    conn.user.is_admin = True

    async def packages(**extra):
        await runtime.websocket.websocket_packages(hass, conn, {"id": 1, **extra})
        return conn.send_result.call_args.args[1]

    initial = await packages()
    assert len(initial["packages"]) == 1
    row = initial["packages"][0]
    key = row["visibility_id"]
    change = {"id": 2, "action": "hide_exceptions", "keys": [key], "entry_ids": ["one"]}
    await runtime.websocket.websocket_visibility(hass, conn, change)
    assert store.async_save.call_args.args == ({"hidden": [key]},)
    assert "private" not in key and len(key) == 64
    hass.bus.async_fire.assert_called_once_with(vis.EVENT_VISIBILITY)
    loaded = domain[vis.DATA_VISIBILITY] = vis.Visibility(hass)
    loaded._store.async_load = AsyncMock(return_value=store.async_save.call_args.args[0])
    await loaded.async_load()
    assert key in loaded.hidden
    for view in ({}, {"entry_ids": ["one"]}, {"entry_ids": ["two"]}):
        data = await packages(**view)
        assert not data["packages"] and data["counts"]["total"] == 0
        assert data["accounts"][0]["counts"]["exception"] == 0
        assert set(data["hidden_items"][0]) == {"source", "visibility_id", "masked_tracking_number"}
    summary = await packages(summary_only=True)
    assert summary["counts"]["exception"] == 0 and key not in json.dumps(summary)
    assert domain[runtime.DATA_COORDINATORS]["one"].data.counts["exception"] == 1
    conn.user.is_admin = False
    assert "hidden_items" not in await packages()
    query = {"id": 3, "entry_id": "one", "parcel_id": row["parcel_id"]}
    await runtime.websocket.websocket_timeline(hass, conn, query)
    assert conn.send_result.call_args.args[1] == {"state": "missing"}
    domain[runtime.DATA_COORDINATORS]["one"].async_timeline.assert_not_awaited()
    restore = {**change, "action": "restore"}
    await runtime.websocket.websocket_visibility(hass, conn, restore)
    assert key in loaded.hidden and conn.send_error.call_args.args[1] == "unauthorized"
    conn.user.is_admin = True
    await runtime.websocket.websocket_visibility(hass, conn, restore)
    assert not loaded.hidden and (await packages())["counts"]["total"] == 1
    domain[runtime.DATA_COORDINATORS]["one"].data = snapshot(runtime, "one", "delivered")
    await runtime.websocket.websocket_visibility(hass, conn, change)
    assert not loaded.hidden and conn.send_error.call_args.args[1] == "changed"
    store.async_save.side_effect = OSError("disk full")
    with pytest.raises(OSError):
        await loaded.async_change({key}, True)
    assert not loaded.hidden


@pytest.mark.asyncio
async def test_on_demand_query_is_bound_to_the_current_account(runtime, monkeypatch):
    entry = SimpleNamespace(
        title="test", data={"platform": "pdd"}, options={}, async_on_unload=MagicMock()
    )
    client = SimpleNamespace(
        async_timeline=AsyncMock(return_value=[runtime.models.TrackingEvent(text="signed")]),
        credential_updates={},
    )
    monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: client)
    coord = runtime.GuoTraceCoordinator(SimpleNamespace(), entry)
    coord.data = snapshot(runtime, "current", "delivered")
    parcel = coord.data.parcels[0]
    wrong = snapshot(runtime, "other").parcels[0]
    assert await coord.async_timeline(wrong.parcel_id) == {"state": "missing"}
    client.async_timeline.assert_not_awaited()
    first = await coord.async_timeline(parcel.parcel_id)
    assert first["timeline"][0]["text"] == "signed"
    assert await coord.async_timeline(parcel.parcel_id) == first
    client.async_timeline.assert_awaited_once_with(parcel.tracking_number)
    assert not parcel.timeline and coord.data.counts["completed"] == 1
    coord._timeline_cache.clear()
    assert (await coord.async_timeline(parcel.parcel_id))["state"] == "busy"
    coord._next_lookup = 0
    client.async_timeline.side_effect = runtime.api.CainiaoAuthError("private credentials")
    assert await coord.async_timeline(parcel.parcel_id) == {"state": "authentication"}
    coord._stop_lookups()
    assert await coord.async_timeline(parcel.parcel_id) == {"state": "missing"}


@pytest.mark.asyncio
async def test_provider_details_from_completed_pdd_xiaomi_and_jd(runtime):
    p = runtime.providers
    pdd = p.PinduoduoClient(None, {"access_token": "sample"})
    pdd._call = AsyncMock(
        return_value={
            "data": {"shipping": {"traces": [{"time": "2026-01-01", "content": "signed"}]}}
        }
    )
    assert (await pdd.async_timeline("SAMPLE12345"))[0].text == "signed"
    mi = p.XiaomiClient(None, {"service_token": "sample", "user_id": "user"})
    mi._list = AsyncMock(
        return_value=[{"mailNo": "SAMPLE12345", "stateDesc": "已签收", "cpCode": "demo"}]
    )
    mi._detail = AsyncMock(return_value=[p.TrackingEvent(text="signed")])
    await mi.async_fetch_snapshot("demo", detail_limit=0)
    mi._detail.assert_not_awaited()
    assert (await mi.async_timeline("SAMPLE12345"))[0].text == "signed"
    assert await mi.async_timeline("other") == []
    jd = p.WebOrderClient(None, "jd", {"cookie": "pin=test; thor=sample"})
    rows = jd._walk_rows(
        [
            {
                "waybillCode": "SAMPLE12345",
                "traceList": [{"trackInfo": "sent", "operateTime": "2026-01-01"}],
            }
        ],
        "demo",
    )
    assert rows[0].timeline[0].text == "sent"
    assert await jd.async_timeline("SAMPLE12345") is None
    assert p._embedded_timeline({"children": [{"traces": [{"text": "another order"}]}]}) == []


@pytest.mark.asyncio
async def test_pending_order_visibility_scope_and_shipping_transition(runtime):
    domain = {runtime.DATA_COORDINATORS: {}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    vis = runtime.visibility
    hidden = domain[vis.DATA_VISIBILITY] = vis.Visibility(hass)
    hidden._store.async_save = AsyncMock()
    key = "a" * 64
    for name in ("one", "two"):
        data = snapshot(runtime, name)
        data.parcels = []
        data.untracked_orders = [{"title": "private", "order_key": key, "kind": "pending_shipment"}]
        domain[runtime.DATA_COORDINATORS][name] = SimpleNamespace(data=data, last_update_success=True)
    conn = MagicMock()
    conn.user.is_admin = False

    async def packages(**extra):
        await runtime.websocket.websocket_packages(hass, conn, {"id": 1, **extra})
        return conn.send_result.call_args.args[1]

    both = await packages()
    assert both["counts"]["total"] == 0
    assert [len(a["untracked_orders"]) for a in both["accounts"]] == [1, 0]
    assert key not in json.dumps(both)
    assert (await packages(entry_ids=["two"]))["accounts"][0]["untracked_orders"]
    summary = await packages(summary_only=True)
    assert summary["pending_orders"] == 1 and "private" not in json.dumps(summary)
    conn.user.is_admin = True
    order = (await packages())["accounts"][0]["untracked_orders"][0]
    assert order["visibility_id"] == key and "order_key" not in order
    change = {"id": 2, "action": "hide", "keys": [key]}
    await runtime.websocket.websocket_visibility(hass, conn, change)
    assert (await packages(summary_only=True))["pending_orders"] == 0
    assert "private" not in json.dumps((await packages())["hidden_items"])
    second = domain[runtime.DATA_COORDINATORS]["two"].data
    parcel = snapshot(runtime, "two").parcels[0]
    parcel.order_key = key
    second.parcels = [parcel]
    second.untracked_orders = []
    assert not (await packages())["packages"]
    await runtime.websocket.websocket_timeline(
        hass, conn, {"id": 3, "entry_id": "two", "parcel_id": parcel.parcel_id}
    )
    assert conn.send_result.call_args.args[1]["state"] == "missing"
    await runtime.websocket.websocket_visibility(
        hass, conn, {**change, "action": "restore", "entry_ids": ["two"]}
    )
    after = await packages()
    assert after["counts"]["total"] == 1 and key not in json.dumps(after)
    assert not any(a["untracked_orders"] for a in after["accounts"])


def paired_accounts(runtime, monkeypatch):
    domain = {runtime.DATA_COORDINATORS: {}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    clients = {}
    for name in ("pdd", "cn", "unrelated"):
        platform = "pdd" if name == "pdd" else "cainiao"
        entry = SimpleNamespace(
            title=name,
            entry_id=name,
            data={"platform": platform},
            options={"cainiao_entry_id": "cn"} if name == "pdd" else {},
            async_on_unload=MagicMock(),
        )
        client = SimpleNamespace(
            async_timeline=AsyncMock(side_effect=runtime.api.CainiaoResponseError("not available")),
            credential_updates={},
            async_shipping_detail=AsyncMock(
                return_value={
                    "timeline": [
                        runtime.models.TrackingEvent(text="signed"),
                        runtime.models.TrackingEvent(text="sent"),
                    ],
                    "carrier": "Courier",
                    "title": "should not replace",
                    "pickup_code": "never",
                }
            ),
        )
        monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: client)
        coord = runtime.GuoTraceCoordinator(hass, entry)
        domain[runtime.DATA_COORDINATORS][name] = coord
        clients[name] = client
    pdd = domain[runtime.DATA_COORDINATORS]["pdd"]
    pdd.data = snapshot(runtime, "pdd", "delivered")
    parcel = pdd.data.parcels[0]
    parcel.source = "pdd"
    parcel.carrier = ""
    parcel.tracking_number = "DEMO987654321"
    parcel.latest_event = "待评价"
    return pdd, clients, domain


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
@pytest.mark.parametrize("exc,kind", [("CainiaoVerificationRequired","verify"), ("CainiaoRateLimitError","limited")])
@pytest.mark.parametrize("first", ["lookup", "supplement", "list"])
async def test_cainiao_request_pause_shared_across_optional_paths(runtime, monkeypatch, platform, exc, kind, first):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    source = domain[runtime.DATA_COORDINATORS]["cn"]
    source.platform = platform
    source.data = snapshot(runtime, "cn")
    source.async_refresh = AsyncMock()
    client = clients["cn"]
    hist = domain["login_history"] = runtime.LoginHistory(pdd.hass)
    now = [1000.0]
    for m in (runtime.coordinator, runtime.supplement):
        monkeypatch.setattr(m, "monotonic", lambda: now[0])
    rejected = getattr(runtime.api, exc)("private")
    parcel = pdd.data.parcels[0]
    key = source.data.parcels[0].parcel_id
    if first == "lookup":
        client.async_timeline.side_effect = rejected
        result = await source.async_timeline(key)
        assert result["state"] == ("verification" if kind=="verify" else "busy")
    elif first == "supplement":
        client.async_shipping_detail.side_effect = rejected
        assert await pdd.supplement.lookup(parcel) == {}
    else:
        client.sync_stage = "list"
        client.async_fetch_snapshot = AsyncMock(side_effect=rejected)
        with pytest.raises(PermissionError if kind=="verify" else RuntimeError):
            await source._async_update_data()
        client.async_fetch_snapshot.assert_awaited_once()
    now[0] += 70
    assert pdd.supplement.status() == "paused"
    assert await pdd.supplement.lookup(parcel) == {}
    assert (await source.async_timeline(key))["state"] == ("verification" if kind=="verify" else "busy")
    assert await source.async_refresh_from_card() == 830
    source.async_refresh.assert_not_awaited()
    assert client.async_shipping_detail.await_count == int(first=="supplement")
    assert client.async_timeline.await_count == int(first=="lookup")
    assert not hist.summary("pdd") and not hist.summary("unrelated")
    report = hist.summary("cn")
    assert report["totals"] == {kind: 1} and report["events"][0]["stage"] == first
    assert "private" not in str(report)
    source.hass.config_entries = SimpleNamespace(async_entries=lambda _: [source.entry])
    rows = []
    runtime.websocket._attach_logins(source.hass, rows, set(), [])
    assert rows[0]["login"]["extra_pause"] == kind
    assert first == "list" or not rows[0].get("reauth")
    other = domain[runtime.DATA_COORDINATORS]["unrelated"]
    other.async_refresh = AsyncMock()
    assert await other.async_refresh_from_card() == 0
    other.async_refresh.assert_awaited_once()
    now[0] += 830
    assert pdd.supplement.status() == "ready"
    assert not source.extra_pause
    assert await source.async_refresh_from_card() == 0
    source.async_refresh.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
@pytest.mark.parametrize("reason", ["limited", "verify"])
async def test_optional_pause_survives_account_reload(runtime, monkeypatch, platform, reason):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    original = domain[runtime.DATA_COORDINATORS]["cn"]
    original.entry.data["platform"] = platform
    now = [1800000025]
    monkeypatch.setattr(runtime.login_history, "time", lambda: now[0])
    monkeypatch.setattr(runtime.coordinator, "monotonic", lambda: now[0])
    history = runtime.LoginHistory(pdd.hass)
    history.add("cn", "supplement", reason)
    history.add("cn", "sync", "success")
    saved = history.store.async_delay_save.call_args.args[0]()
    now[0] += 120
    fresh = runtime.LoginHistory(pdd.hass)
    fresh.store.async_load = AsyncMock(return_value=saved)
    await fresh.async_load()
    domain["login_history"] = fresh
    monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: clients["cn"])
    source = runtime.GuoTraceCoordinator(pdd.hass, original.entry)
    domain[runtime.DATA_COORDINATORS]["cn"] = source
    source.data = snapshot(runtime, "cn")
    source.async_refresh = AsyncMock()
    assert await pdd.supplement.lookup(pdd.data.parcels[0]) == {}
    clients["cn"].async_shipping_detail.assert_not_awaited()
    assert source.extra_pause == reason and pdd.supplement.status() == "paused"
    assert 780 <= await source.async_refresh_from_card() < 840
    source.async_refresh.assert_not_awaited()
    assert (await source.async_timeline(source.data.parcels[0].parcel_id))["state"] == (
        "verification" if reason == "verify" else "busy")
    clients["cn"].async_timeline.assert_not_awaited()
    assert fresh.summary("cn")["totals"] == {reason: 1, "success": 1}
    now[0] += 840
    assert source.extra_pause == ""
    assert pdd.supplement.status() == "ready"
    assert await source.async_refresh_from_card() == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["token_refresh", "limited"])
async def test_list_startup_retry_observes_prior_failure_without_extending_it(runtime, monkeypatch, reason):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    original = domain[runtime.DATA_COORDINATORS]["cn"]
    now = [1800000000]
    monkeypatch.setattr(runtime.login_history, "time", lambda: now[0])
    monkeypatch.setattr(runtime.coordinator, "monotonic", lambda: now[0])
    history = domain["login_history"] = runtime.LoginHistory(pdd.hass)
    history.add("cn", "list", reason)
    client = clients["cn"]
    monkeypatch.setattr(runtime.coordinator, "create_provider_client", lambda *_: client)
    client.async_fetch_snapshot = AsyncMock(return_value=snapshot(runtime, "cn"))
    for delay in [5, 60, 899]:
        now[0] = 1800000000 + delay
        reloaded = runtime.GuoTraceCoordinator(pdd.hass, original.entry)
        with pytest.raises(RuntimeError, match="暂缓"):
            await reloaded._async_update_data()
        client.async_fetch_snapshot.assert_not_awaited()
        assert not reloaded.sync_log
        assert history.summary("cn")["totals"] == {reason: 1}
    now[0] = 1800000960
    await reloaded._async_update_data()
    client.async_fetch_snapshot.assert_awaited_once()
    assert history.summary("cn")["totals"]["success"] == 1


@pytest.mark.asyncio
async def test_restart_backoff_scope_and_reauthentication(runtime, monkeypatch):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    now = [1800000059]
    monkeypatch.setattr(runtime.login_history, "time", lambda: now[0])
    history = domain["login_history"] = runtime.LoginHistory(pdd.hass)
    history.add("cn", "list", "token_refresh")
    history.add("cn", "save", "temporary_saved")
    assert history.retry_window("cn", initial=True) == ("token_refresh", 901)
    assert history.retry_window("unrelated", initial=True) == ("", 0)
    history.add("cn", "sync", "success")
    history.add("cn", "lookup", "verify")
    assert history.retry_window("cn", initial=True) == ("", 0)
    assert history.retry_window("cn", initial=False) == ("verify", 901)
    history.add("cn", "list", "limited")
    history.add("cn", "reauth", "reauth_ok")
    assert history.retry_window("cn", initial=False) == ("", 0)
    assert history.retry_window("cn", initial=True) == ("", 0)
    history.add("cn", "page", "token_refresh")
    assert history.retry_window("cn", initial=True) == ("", 0)
    history.add("cn", "list", "limited")
    now[0] -= 120
    assert history.retry_window("cn", initial=False) == ("", 0)
    assert history.retry_window("cn", initial=True) == ("", 0)


@pytest.mark.asyncio
async def test_paired_verification_blocks_already_queued_card_refresh(runtime, monkeypatch):
    wait = import_module(runtime.GuoTraceCoordinator.__module__)._wait_seconds
    assert [wait(t) for t in (900.0000000001, 59.5, 0.0000001)] == [900, 60, 1]
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    source = domain[runtime.DATA_COORDINATORS]["cn"]
    source.async_refresh = AsyncMock()
    started, release = asyncio.Event(), asyncio.Event()

    async def denied(_):
        started.set()
        await release.wait()
        raise runtime.api.CainiaoVerificationRequired("synthetic")

    clients["cn"].async_shipping_detail.side_effect = denied
    pending = asyncio.create_task(pdd.supplement.lookup(pdd.data.parcels[0]))
    await asyncio.wait_for(started.wait(), 2)
    manual = asyncio.create_task(source.async_refresh_from_card())
    await asyncio.sleep(0)
    release.set()
    assert not await pending
    assert 0 < await manual <= 900
    source.async_refresh.assert_not_awaited()
    clients["cn"].async_fetch_snapshot = AsyncMock(return_value=snapshot(runtime,"cn"))
    await source._async_update_data()
    clients["cn"].async_fetch_snapshot.assert_awaited_once()
    assert source.extra_pause == "verify"


@pytest.mark.asyncio
async def test_partial_limited_preserves_list_and_blocks_extra_requests(runtime, monkeypatch):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    source = domain[runtime.DATA_COORDINATORS]["cn"]
    client = clients["cn"]
    client.sync_issue = "limited"
    client.sync_stage = "page"
    client.async_fetch_snapshot = AsyncMock(return_value=replace(snapshot(runtime,"cn"), partial=True))
    source.data = await source._async_update_data()
    assert source.data.parcels and source.extra_pause == "limited"
    assert not await pdd.supplement.lookup(pdd.data.parcels[0])
    clients["cn"].async_shipping_detail.assert_not_awaited()


@pytest.mark.asyncio
async def test_pdd_manual_cainiao_fallback_is_paired_and_scoped(runtime, monkeypatch):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    parcel = pdd.data.parcels[0]
    assert not await pdd.supplement.enrich(pdd.data, 0)
    assert (await pdd.async_timeline("not-a-parcel"))["state"] == "missing"
    clients["cn"].async_shipping_detail.assert_not_awaited()
    result = await pdd.async_timeline(parcel.parcel_id)
    assert result["timeline_source"] == "cainiao" and len(result["timeline"]) == 2
    assert result["carrier"] == "Courier" and "never" not in json.dumps(result)
    clients["cn"].async_shipping_detail.assert_awaited_once_with(parcel.tracking_number)
    clients["unrelated"].async_shipping_detail.assert_not_awaited()
    assert not parcel.timeline and pdd.data.counts["completed"] == 1
    assert await pdd.supplement.enrich(pdd.data, 1)
    assert parcel.timeline_source == "cainiao" and parcel.latest_event == "signed"
    assert parcel.as_dict()["timeline_source"] == "cainiao"
    assert parcel.title == "private product" and parcel.pickup_code == "private code"
    assert parcel.source == "pdd" and parcel.carrier == "Courier"
    assert (
        pdd.data.counts["completed"] == 1 and clients["cn"].async_shipping_detail.await_count == 1
    )


@pytest.mark.asyncio
async def test_pdd_auto_budget_and_hidden_waybills(runtime, monkeypatch):
    from dataclasses import replace

    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    parcels = pdd.data.parcels = [
        replace(pdd.data.parcels[0], tracking_number=f"TEST98765432{i}") for i in range(5)
    ]
    vis = runtime.visibility
    domain[vis.DATA_VISIBILITY] = SimpleNamespace(hidden={vis.shipment_key(parcels[0])})
    parcels[4].canonical_status = runtime.models.ParcelStatus.IN_TRANSIT
    assert await pdd.supplement.enrich(pdd.data, 12)
    assert clients["cn"].async_shipping_detail.await_count == 2
    assert not parcels[0].timeline and parcels[4].timeline
    assert await pdd.supplement.enrich(pdd.data, 12)
    assert clients["cn"].async_shipping_detail.await_count == 4
    assert not parcels[0].timeline and all(p.timeline for p in parcels[1:])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reason", ["off", "removed", "wrong_platform", "masked", "provider_auth", "unload"]
)
async def test_pdd_supplement_fails_closed(runtime, monkeypatch, reason):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    source = domain[runtime.DATA_COORDINATORS]["cn"]
    parcel = pdd.data.parcels[0]
    if reason == "off":
        pdd.supplement.entry_id = "off"
    if reason == "removed":
        domain[runtime.DATA_COORDINATORS].pop("cn")
    if reason == "wrong_platform":
        source.platform = "pdd"
    if reason == "masked":
        parcel.tracking_number = "AB***456789"
    if reason == "provider_auth":
        clients["cn"].async_shipping_detail.side_effect = runtime.api.CainiaoAuthError("private")
    if reason == "unload":

        async def unload(_):
            source._stop_lookups()
            return {"carrier": "wrong"}

        clients["cn"].async_shipping_detail.side_effect = unload
    assert not await pdd.supplement.enrich(pdd.data, 12)
    assert not parcel.timeline and not parcel.carrier
    assert clients["cn"].async_shipping_detail.await_count == int(
        reason in {"provider_auth", "unload"}
    )
    clients["unrelated"].async_shipping_detail.assert_not_awaited()


def courier_fixture(runtime, monkeypatch):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    pdd.supplement.entry_id = "off"
    cn = domain[runtime.DATA_COORDINATORS]["cn"]
    cn.data = snapshot(runtime, "other")
    parcel = pdd.data.parcels[0]
    cn.data.parcels[0].tracking_number = parcel.tracking_number
    cn.data.parcels[0].carrier = ""
    pdd.data.platform = "pdd"
    api = domain[runtime.DATA_COURIER] = runtime.courier.CourierFallback(pdd.hass)
    api.store.async_save = AsyncMock()
    api.settings = {"service": "kuaidi100", "customer": "demo", "api_key": "fake"}
    request = AsyncMock(return_value=[{"text": "from API", "time": "2026-01-22 01:00:00"}])
    monkeypatch.setattr(runtime.courier, "query", request)
    return pdd, cn, parcel, api, request


@pytest.mark.asyncio
async def test_external_only_after_exhausting_all_matching_accounts(runtime, monkeypatch):
    import asyncio

    pdd, cn, parcel, api, request = courier_fixture(runtime, monkeypatch)
    offer = await api.resolve(parcel)
    assert offer["state"] == "api_offer" and not offer["carrier_id"]
    assert {"provider", "carriers"} <= offer.keys()
    assert "fake" not in json.dumps(offer)
    request.assert_not_awaited()
    assert pdd.client.async_timeline.await_count == cn.client.async_timeline.await_count == 1
    first, other = await asyncio.gather(
        *(api.resolve(parcel, "kuaidi100", "zhongtong") for _ in range(2))
    )
    assert first == other and first["timeline_source"] == "kuaidi100"
    request.assert_awaited_once_with(
        "kuaidi100", "demo", "fake", "zhongtong", parcel.tracking_number
    )
    cn.data.parcels[0].timeline = [runtime.models.TrackingEvent(text="local")]
    assert (await api.resolve(parcel))["timeline"][0]["text"] == "local"


@pytest.mark.asyncio
async def test_external_manual_requires_admin_and_opaque_lookup(runtime, monkeypatch):
    pdd, _, parcel, api, request = courier_fixture(runtime, monkeypatch)
    msg = {
        "entry_id": "pdd",
        "parcel_id": parcel.parcel_id,
        "id": 1,
        "provider": "kuaidi100",
        "carrier_id": "zhongtong",
    }
    conn = MagicMock()
    conn.user.is_admin = False
    await runtime.websocket.websocket_timeline(pdd.hass, conn, msg)
    conn.send_error.assert_called_once()
    conn.user.is_admin = True
    await runtime.websocket.websocket_timeline(pdd.hass, conn, {**msg, "parcel_id": "NOT_PRESENT"})
    request.assert_not_awaited()
    await runtime.websocket.websocket_timeline(pdd.hass, conn, msg)
    assert conn.send_result.call_args.args[1]["timeline_source"] == "kuaidi100"
    request.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reason",
    [
        "disabled",
        "hidden",
        "incomplete",
        "no_key",
        "wrong_service",
        "trace",
        "verification",
        "stale",
        "replaced",
    ],
)
async def test_no_unwanted_external_disclosure(runtime, monkeypatch, reason):
    pdd, cn, parcel, api, request = courier_fixture(runtime, monkeypatch)
    if reason == "disabled":
        api.settings = {}
    if reason == "hidden":
        vis = runtime.visibility
        pdd.hass.data[runtime.DOMAIN][vis.DATA_VISIBILITY] = SimpleNamespace(
            hidden={vis.shipment_key(parcel)}
        )
    if reason == "incomplete":
        parcel.tracking_number = "123****321"
    if reason == "no_key":
        parcel.tracking_number = ""
    if reason == "trace":
        cn.client.async_timeline.side_effect = None
        cn.client.async_timeline.return_value = [runtime.models.TrackingEvent(text="own")]
    if reason == "verification":
        cn.client.async_timeline.side_effect = runtime.api.CainiaoVerificationRequired("verify")
    if reason == "stale":
        cn.last_update_success = False
    if reason == "replaced":

        async def swap(_):
            pdd.data = snapshot(runtime, "replacement")
            return []

        cn.client.async_timeline.side_effect = swap
    result = await api.resolve(
        parcel, "kdniao" if reason == "wrong_service" else "kuaidi100", "zhongtong"
    )
    if reason == "trace":
        assert result["timeline"][0]["text"] == "own"
    request.assert_not_awaited()


@pytest.mark.asyncio
async def test_paired_cainiao_precedes_external_and_periodic_calls_obey_budget(
    runtime, monkeypatch
):
    from dataclasses import replace

    pdd, cn, parcel, api, request = courier_fixture(runtime, monkeypatch)
    cn.data.parcels = []
    pdd.supplement.entry_id = "cn"
    first = await api.resolve(parcel, "kuaidi100", "zhongtong")
    assert first["timeline_source"] == "cainiao"
    request.assert_not_awaited()
    pdd.supplement.entry_id = "off"
    pdd._timeline_cache.clear()
    pdd._next_lookup = 0
    active = runtime.models.ParcelStatus.IN_TRANSIT
    pdd.data.parcels = [parcel] + [
        replace(
            parcel, tracking_number=f"TRACK98765432{n}", carrier="中通快递", canonical_status=active
        )
        for n in range(3)
    ]
    await api.poll(None)
    request.assert_not_awaited()
    assert await api.configure({"service": "kuaidi100", "automatic": True})
    await api.poll(None)
    request.assert_awaited_once()
    assert request.call_args.args[-1].startswith("TRACK")
    assert not await api.configure({"service": "kdniao"})
    assert await api.configure({"service": "off"})
    assert api.store.async_save.call_args.args == ({},) and not api.cache
    assert api.service == "off"


@pytest.mark.parametrize("provider", ["kuaidi100", "kdniao", "kdniao_8001"])
def test_courier_signed_forms_and_waybill_validation(runtime, provider):
    from base64 import b64encode
    from hashlib import md5

    module = runtime.courier
    number = "TEST12345678"
    url, fields = module._form(provider, "example", "synthetic-key", "zhongtong", number)
    assert url.startswith("https://") and "synthetic-key" not in str(fields)
    if provider == "kuaidi100":
        expected = md5((fields["param"] + "synthetic-keyexample").encode()).hexdigest().upper()
        assert fields["sign"] == expected
        raw = {
            "status": "200",
            "nu": number,
            "com": "zhongtong",
            "data": [{"context": "demo", "ftime": "2026-12-12 09:00:00"}],
        }
    else:
        expected = b64encode(
            md5((fields["RequestData"] + "synthetic-key").encode()).hexdigest().encode()
        ).decode()
        assert fields["DataSign"] == expected and fields["RequestType"] == (
            "1002" if provider == "kdniao" else "8001"
        )
        raw = {
            "Success": True,
            "LogisticCode": number,
            "ShipperCode": "ZTO",
            "Traces": [{"AcceptStation": "demo", "AcceptTime": "2026/12/12 09:00:00"}],
        }
    assert module._parse(provider, raw, "zhongtong", number) == [
        {"time": "2026-12-12 09:00:00", "text": "demo"}
    ]
    assert module._parse(provider, raw, "zhongtong", "ANOTHER1234") is None
    assert module._parse(provider, raw, "yuantong", number) is None
    assert module._parse(provider, {}, "zhongtong", number) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
@pytest.mark.parametrize(
    ("event", "when", "expected"),
    [
        ("[自提点]已签收，签收人凭取货码", "2026-12-12T12:00:00+08:00", True),
        ("[自提点]已签收，签收人凭取货码签收。", "2026-12-12T10:00:00+08:00", True),
        ("[自提点]已签收，签收人凭取货码签收。", "2026-12-11T10:00:00+08:00", False),
        ("[自提点]已签收，签收人凭取货码签收。", "", False),
        ("包裹已签收！（凭取件码）", "2026-12-12T12:00:00+08:00", True),
        ("驿站已签收，请凭取件码来取", "2026-12-12T12:00:00+08:00", False),
        ("包裹已签收！（凭取件码）", "2026-12-11T12:00:00+08:00", False),
    ],
)
async def test_fresh_pickup_from_open_dialog_repairs_stale_count(
    runtime, platform, event, when, expected
):
    entry = SimpleNamespace(
        title="demo",
        data={"platform": platform, "cookie": "unb=demo"},
        options={},
        async_on_unload=MagicMock(),
    )
    coord = runtime.GuoTraceCoordinator(SimpleNamespace(), entry)
    coord.data = snapshot(runtime, "current", "ready_for_pickup")
    coord.async_set_updated_data = MagicMock(
        side_effect=lambda value: setattr(coord, "data", value)
    )
    parcel = coord.data.parcels[0]
    parcel.source = platform
    parcel.raw_status = "待取件"
    parcel.latest_time = "2026-12-12T10:00:00+08:00"
    parcel.timeline = [runtime.models.TrackingEvent(text="旧记录")] * 2
    client = getattr(coord.client, "_cainiao", coord.client)
    client._async_detail = AsyncMock(
        return_value={"timeline": [runtime.models.TrackingEvent(time=when, text=event)]}
    )
    result = await coord.async_timeline(parcel.parcel_id)
    assert bool(result.get("pickup_confirmed")) == expected
    assert coord.data.counts["completed"] == int(expected)
    assert coord.data.counts["ready_for_pickup"] == int(not expected)
    assert bool(coord.data.parcels[0].as_dict()["pickup_code"]) != expected
    assert bool(client._detail_cache) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
@pytest.mark.parametrize(
    ("event", "when", "delivered"),
    [
        ("本人已签收。", "2026-12-12T12:00:00+08:00", True),
        ("收件人签收", "2026-12-12T12:00:00+08:00", True),
        ("本人签收！", "2026-12-12T12:00:00+08:00", True),
        ("收件人已签收", "2026-12-12T12:00:00+08:00", True),
        ("已签收", "2026-12-12T12:00:00+08:00", False),
        ("驿站已签收，请凭码取件", "2026-12-12T12:00:00+08:00", False),
        ("本人签收后请联系", "2026-12-12T12:00:00+08:00", False),
        ("本人已签收", "2026-12-11T12:00:00+08:00", False),
        ("本人签收", "2026-12-12T09:30:00+08:00", False),
        ("本人已签收", "", False),
    ],
)
async def test_detail_confirms_explicit_recipient_signature(runtime, platform, event, when, delivered):
    entry = SimpleNamespace(
        title="demo", data={"platform": platform, "cookie": "unb=demo"},
        options={}, async_on_unload=MagicMock(),
    )
    coord = runtime.GuoTraceCoordinator(SimpleNamespace(), entry)
    coord.data = snapshot(runtime, "current", "ready_for_pickup")
    coord.async_set_updated_data = MagicMock(
        side_effect=lambda value: setattr(coord, "data", value)
    )
    parcel = coord.data.parcels[0]
    parcel.source = platform
    parcel.raw_status = "待取件"
    parcel.signed_time = "2026-12-12T09:00:00+08:00"
    parcel.latest_time = "2026-12-12T10:00:00+08:00"
    parcel.timeline = [runtime.models.TrackingEvent(text="旧记录")] * 2
    client = getattr(coord.client, "_cainiao", coord.client)
    client._async_detail = AsyncMock(
        return_value={"timeline": [runtime.models.TrackingEvent(time=when, text=event)]}
    )

    result = await coord.async_timeline(parcel.parcel_id)

    assert result.get("completion_status") == ("delivered" if delivered else None)
    assert result.get("completion_time") == (when if delivered else None)
    if delivered:
        assert coord.data.parcels[0].signed_time == when
        again = replace(parcel)
        client._apply_detail(again, client._detail_cache[parcel.tracking_number.upper()], cached=True)
        assert again.signed_time == when and again.canonical_status.value == "delivered"
        later = replace(parcel, latest_time="2026-12-12T13:00:00+08:00")
        client._apply_detail(later, client._detail_cache[parcel.tracking_number.upper()], cached=True)
        assert later.canonical_status.value == "ready_for_pickup"
    assert coord.data.counts["delivered"] == int(delivered)
    assert coord.data.counts["ready_for_pickup"] == int(not delivered)
    assert bool(coord.data.parcels[0].as_dict()["pickup_code"]) != delivered


@pytest.mark.asyncio
async def test_bound_cainiao_numbers_are_separate_in_detail_summary_and_refresh(runtime):
    def row(index, kind, label, phone, bound=False):
        return {
            "mailNo": f"TEST{index:08}", "type": kind,
            "featureObj": ({"binding": "1", "bindingType": "0", "bindingRemark": "private"}
                           if bound else {"bindingType": 1, "receiverPhoneRelation": "0"}),
            "receiverName": label, "encryReceiverTel": phone,
            "packageItem": [{"itemTitle": f"product{index}"}],
            "logisticsStatus": "SIGN",
        }

    async def make(key, rows):
        c = runtime.api.CainiaoClient(None, f"unb={key}")
        c._async_call = AsyncMock(return_value={"data": {"packages": rows}})
        snap = await c.async_fetch_snapshot(key, detail_limit=0)
        return SimpleNamespace(data=snap, last_update_success=True, async_refresh_from_card=AsyncMock(return_value=0))

    # Both accounts can see all 47 shipments. Only the second account has
    # a direct record for item 46. Item 47 uses the same phone with another name.
    first = [row(i, 3, "甲**甲", "token-A") for i in range(1, 46)]
    second = [row(i, "2", "甲**甲", "token-A", True) for i in range(1, 46)]
    first.extend([row(46, 2, "乙**乙", "token-B", True), row(47, 2, "甲**甲", "token-B", True)])
    second.extend([row(47, 2, "甲**甲", "token-B"), row(46, 3, "乙**乙", "token-B")])
    accounts = {"a": await make("a", first), "b": await make("b", second)}
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    conn = MagicMock()

    async def request(**extra):
        await runtime.websocket.websocket_packages(hass, conn, {"id": 1, **extra})
        data = conn.send_result.call_args.args[1]
        assert all(token not in json.dumps(data, ensure_ascii=False) for token in ("token-", "**甲", "private"))
        return data

    all_rows = await request()
    assert all_rows["counts"]["total"] == 47
    assert accounts["b"].data.counts["completed"] == 1
    assert (await request(entry_ids=["b"], summary_only=True))["counts"]["total"] == 1
    single = await request(entry_ids=["b"], refresh=True)
    assert single["scope_counts"] == {"direct": 1, "linked": 45, "uncertain": 1}
    assert [p["title"] for p in single["packages"]] == ["product46"]
    assert single["accounts"][0]["counts"]["total"] == 1
    assert (await request(entry_ids=["a"]))["counts"]["total"] == 45
    assert (await request(entry_ids=["b"], account_scope="linked"))["counts"]["total"] == 45
    assert (await request(entry_ids=["b"], account_scope="uncertain"))["packages"][0]["title"] == "product47"
    accounts.pop("a")
    assert (await request(entry_ids=["b"]))["counts"]["total"] == 1


@pytest.mark.asyncio
async def test_scoped_hidden_and_pending_do_not_leak_between_tabs(runtime):
    snap = snapshot(runtime, "a", "ready_for_pickup")
    snap.platform = "taobao"
    parcel = snap.parcels[0]
    parcel.account_scope = "linked"
    snap.untracked_orders = [
        {"order_key": "o1", "title": "local", "account_scope": "direct"},
        {"order_key": "o2", "title": "separate", "account_scope": "linked"},
    ]
    coordinator = SimpleNamespace(data=snap, last_update_success=True)
    hass = SimpleNamespace(data={runtime.DOMAIN: {
        runtime.DATA_COORDINATORS: {"a": coordinator},
        runtime.visibility.DATA_VISIBILITY: SimpleNamespace(
            hidden={runtime.visibility.shipment_key(parcel)}
        ),
    }})
    conn = MagicMock()
    conn.user.is_admin = True

    async def fetch(**extra):
        await runtime.websocket.websocket_packages(hass, conn, {"id": 1, "entry_ids": ["a"], **extra})
        return conn.send_result.call_args.args[1]

    current = await fetch()
    assert not current["hidden_items"] and "separate" not in json.dumps(current)
    assert current["scope_orders"] == {"direct": 1, "linked": 1, "uncertain": 0}
    assert current["scope_counts"]["linked"] == 0
    assert (await fetch(summary_only=True))["pending_orders"] == 1
    linked = await fetch(account_scope="linked")
    assert len(linked["hidden_items"]) == 1 and not linked["packages"]
    assert [o["title"] for o in linked["accounts"][0]["untracked_orders"]] == ["separate"]


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
async def test_no_direct_shipment_explains_zero_and_allows_count_opt_in(runtime, platform):
    client = runtime.api.CainiaoClient(None, "unb=demo")
    client._async_call = AsyncMock(return_value={"data": {"packages": [
        {"mailNo": "TEST1234567", "type": 2, "featureObj": {"bindingType": 1},
         "logisticsStatusDesc": "待取件"},
        {"mailNo": "TEST1234568", "type": 2, "featureObj": {"bindingType": 0, "binding": True},
         "logisticsStatusDesc": "待取件"},
    ]}})
    snap = await client.async_fetch_snapshot("private", detail_limit=0)
    snap.platform = platform
    entry = SimpleNamespace(data={"platform": platform}, options={}, version=2,
                            runtime_data=SimpleNamespace(data=snap, last_update_success=True))
    report = runtime.diagnostics.async_get_config_entry_diagnostics
    info = (await report(None, entry))["snapshot"]
    assert info["counts"]["total"] == 0
    assert info["scope_counts"] == {"direct": 0, "linked": 1, "uncertain": 1}
    assert info["scope_ready_for_pickup"] == info["scope_counts"]
    assert "private" not in json.dumps(info) and "TEST" not in json.dumps(info)
    entry.options["include_other_scopes"] = True
    info = (await report(None, entry))["snapshot"]
    assert info["counts"]["total"] == info["counts"]["active"] == info["counts"]["ready_for_pickup"] == 2
    assert snap.counts["total"] == 0
    assert [p.account_scope for p in snap.parcels] == ["uncertain", "linked"]


@pytest.mark.asyncio
async def test_pdd_second_account_uses_own_order_on_missing_trace(runtime):
    tracking = "TEST12345678"
    for index in (1, 2):
        pdd = runtime.providers.PinduoduoClient(
            None, {"cookie": f"PDDAccessToken=example; pdd_user_id={index}"}
        )
        sn = f"123456-PRIVATE{index}"
        pdd._orders = AsyncMock(return_value=[{"trackingNumber": tracking, "orderSn": sn}])
        success = {"result": {"shipping": {"tracking_number": tracking, "traces": [{"info": f"ok{index}"}]}}}
        pdd._call = AsyncMock(side_effect=[
            {"success": True, "result": {"count": 0}},
            *([runtime.api.CainiaoResponseError("not available")] if index == 2 else []),
            success,
        ])
        snap = await pdd.async_fetch_snapshot("demo", detail_limit=0)
        assert sn not in repr(snap) and sn not in json.dumps(snap.parcels[0].as_dict())
        events = await pdd.async_timeline(tracking)
        assert events[0].text == f"ok{index}"
        assert pdd._call.await_count == index + 1
        if index == 2:
            assert pdd._call.call_args.args == ("/api/express/dsd/trackbox/shipping/track",
                {"order_sn": sn, "source_type": None, "entry_source": None, "query_type": 1})


@pytest.mark.asyncio
async def test_pdd_forecast_is_waybill_scoped_and_does_not_share_private_map(runtime):
    client = runtime.providers.PinduoduoClient(None, {"access_token": "sample"})
    number = "DEMO87654321"
    parcel = runtime.providers.Parcel(account_id="p", account_name="test", tracking_number=number)
    shipping = {"tracking_number":"DEMO87654322", "gis_trace":{"car_location":"PRIVATE"},
                "time_forecast":{"time_forecast_desc":"预计明天送达"},
                "traces":[{"info":"到达","city_name":"苏州市"}]}
    client._call = AsyncMock(return_value={"result":{"shipping":shipping}})
    with pytest.raises(runtime.api.CainiaoResponseError):
        await client._detail(number, parcel=parcel)
    assert not parcel.estimated_delivery
    shipping["tracking_number"] = number
    events = await client._detail(number, parcel=parcel)
    assert parcel.estimated_delivery == "预计明天送达"
    assert events[0].location == "苏州市"
    assert "PRIVATE" not in json.dumps(parcel.as_dict())


@pytest.mark.asyncio
async def test_pdd_station_source_is_data_only_and_retired_on_refresh(runtime):
    client = runtime.providers.PinduoduoClient(None, {"access_token": "sample"})
    number = "DEMO87654321"
    row = {"tracking_number": number, "pick_code": "1-2-3",
           "jump_url": "https://invalid.example/ignore?order_sn=1234-56789&source_type=9"}
    client._call = AsyncMock(side_effect=[
        {"success": True, "result": {"combine_list": [{"list": [row]}]}},
        {"shipping": {"traces": []}},
        {"shipping": {"tracking_number": number, "traces": [{"info": "已放入驿站"}]}},
        {"success": True, "result": {"count": 0}},
        {},
    ])
    snap = await client.async_fetch_snapshot("demo", detail_limit=1)
    assert snap.parcels[0].timeline[0].text == "已放入驿站"
    assert snap.parcels[0].pickup_code == "1-2-3"
    assert "1234-56789" not in repr(snap)
    assert client._call.call_args.args[0] == "/api/express/dsd/trackbox/shipping/track"
    assert client._call.call_args.args[1]["source_type"] == 9
    await client.async_fetch_snapshot("demo", detail_limit=0)
    assert not await client.async_timeline(number)
    assert client._call.await_count == 5


@pytest.mark.asyncio
@pytest.mark.parametrize("error", ["CainiaoAuthError", "CainiaoRateLimitError",
                                   "CainiaoVerificationRequired", "CainiaoConnectionError"])
async def test_pdd_no_second_call_on_login_throttle_or_network_error(runtime, error):
    client = runtime.providers.PinduoduoClient(None, {"access_token": "example"})
    ref = runtime.providers._OrderLookup("TEST12345678", "321-123", None)
    failure = getattr(runtime.api, error)
    client._call = AsyncMock(side_effect=failure("test"))
    with pytest.raises(failure):
        await client._detail(ref.tracking, ref)
    assert client._call.await_count == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("mismatch", [{"tracking_number": "OTHER12345"}, {"order_sn": "other"}])
async def test_pdd_wrong_shipment_rejected(runtime, mismatch):
    client = runtime.providers.PinduoduoClient(None, {"access_token": "example"})
    ref = runtime.providers._OrderLookup("TEST12345678", "321-123", None)
    client._call = AsyncMock(side_effect=[
        {}, {"data": {"shipping": {**mismatch, "traces": [{"info": "wrong"}]}}},
    ])
    with pytest.raises(runtime.api.CainiaoResponseError):
        await client._detail(ref.tracking, ref)


@pytest.mark.asyncio
async def test_pdd_unavailable_supplement_distinct_from_empty_and_off(runtime, monkeypatch):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    parcel = pdd.data.parcels[0]
    clients["cn"].async_shipping_detail.return_value = {}
    cn = domain[runtime.DATA_COORDINATORS]["cn"]
    for state in ("ready", "paused", "unavailable", "off"):
        pdd._timeline_cache.clear()
        pdd.supplement.clear()
        pdd._next_lookup = 0
        if state == "paused":
            cn._supplement_after = float("inf")
        if state == "unavailable":
            cn.last_update_success = False
        if state == "off":
            pdd.supplement.entry_id = "off"
        result = await pdd.async_timeline(parcel.parcel_id)
        assert result == {"state": "no_trace", "timeline": [], "pdd_supplement": state}
    clients["cn"].async_shipping_detail.assert_awaited_once()
    clients["unrelated"].async_shipping_detail.assert_not_awaited()


def order_coord(runtime, platform):
    cookie = ("PDDAccessToken=example; pdd_user_id=123" if platform == "pdd"
              else "thor=example; pin=demo")
    entry = SimpleNamespace(
        entry_id="example", title="test", data={"platform": platform, "cookie": cookie},
        options={"detail_limit": 0}, async_on_unload=MagicMock(),
    )
    hass = SimpleNamespace(
        data={}, async_create_background_task=lambda coro, name: asyncio.create_task(coro, name=name)
    )
    coord = runtime.GuoTraceCoordinator(hass, entry)
    coord._save_credentials = MagicMock()
    coord.async_set_updated_data = MagicMock(side_effect=lambda data: setattr(coord, "data", data))
    coord.supplement.enrich = AsyncMock(return_value=False)
    return coord


@pytest.mark.asyncio
async def test_history_is_background_distinct_and_per_account(runtime, monkeypatch):
    coord = order_coord(runtime, "pdd")
    client = coord.client
    client._call = AsyncMock(return_value={"success": True, "result": {"count": 0}})
    tab = [{"orderSn": str(i), "orderStatusPrompt": "已取消"} for i in range(10, 20)]
    tab[0]["orderStatusPrompt"] = "待发货"
    client._orders = AsyncMock(side_effect=[[], tab[:1], tab] * 2)
    raw = [
        {"order_sn": str(i), "order_status_prompt": "已完成", "tracking_number": f"TEST{i:08d}",
         "order_goods": [{"goods_name": "sample", "thumb_url": "//example.com/img"}]}
        for i in range(20, 180)
    ]
    raw.extend([{"order_sn": "10", "order_status_prompt": "已取消"},
                {"order_sn": "180", "order_status_prompt": "退款成功"}])
    worker = MagicMock(return_value={"state": "complete", "pages": 18, "rows": raw})
    monkeypatch.setattr(runtime.providers, "_render_orders", worker)
    await coord.async_config_entry_first_refresh()
    assert coord.data.order_summary["history_loading"] == 1
    assert coord.data.order_summary["pending"] == 1
    assert (coord.data.pdd_recent_state, coord.data.pdd_history_state) == ("success", "running")
    await coord._history_task
    assert (coord.data.pdd_recent_state, coord.data.pdd_history_state) == ("success", "complete")
    assert coord.data.order_summary == {
        "visible": 171, "pending": 1, "without_tracking": 11,
        "history_pages": 18, "history_complete": 1, "history_loading": 0,
    }
    assert coord.data.counts["total"] == 160
    assert coord.data.parcels[0].image_url == "https://example.com/img"
    historical = coord.data.parcels[0]
    client._call.side_effect = [{}, {"shipping": {"traces": [{"info": "signed"}]}},
                                {"success": True, "result": {"count": 0}}]
    result = await coord.async_timeline(historical.parcel_id)
    assert result["timeline"][0]["text"] == "signed"
    assert client._call.call_args.args[1]["order_sn"] == "20"
    assert not any("order_sn" in order for order in coord.data.untracked_orders)
    assert coord.data.revision == 2
    assert (await coord._async_update_data()).counts["total"] == 160
    worker.assert_called_once()
    assert not order_coord(runtime, "pdd").client._history
    client.accept_history("interrupted", 1, {})
    assert client.with_history(coord._recent_snapshot).partial
    assert client.with_history(coord._recent_snapshot).counts["total"] == 160
    client.accept_history("mismatch", 0, {})
    assert client.with_history(coord._recent_snapshot).counts["total"] == 0
    assert not client._history_lookups and not client._lookups
    coord._stop_lookups()
    assert coord._history_stop.is_set()


@pytest.mark.asyncio
@pytest.mark.parametrize(("platform","cookie"), [
    ("jd","pin=demo; thor=initial"),
    ("cainiao","unb=demo; _m_h5_tk=initial"),
    ("pdd","PDDAccessToken=initial; pdd_user_id=demo"),
])
async def test_late_renewal_cannot_overwrite_manual_reauth(runtime, platform, cookie):
    entry = SimpleNamespace(
        entry_id="id", title="demo", data={"platform":platform,"cookie":cookie},
        options={}, async_on_unload=MagicMock(),
    )
    hass = SimpleNamespace(config_entries=MagicMock())
    coord = runtime.coordinator.GuoTraceCoordinator(hass, entry)
    entry.data = {**entry.data, "cookie":cookie.replace("initial", "manual")}
    coord.client = SimpleNamespace(credential_updates={"cookie":cookie.replace("initial","late")})
    coord._save_credentials()
    hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_jd_transient_preserves_time_but_never_extends_or_hides_reauth(runtime, monkeypatch):
    coord = order_coord(runtime, "jd")
    success = runtime.providers._snapshot("jd", "test", "sample", [])
    success.order_summary = {"visible": 1, "without_tracking": 1}
    success.untracked_orders = [{"status": "已完成"}]
    failed = runtime.providers._snapshot("jd", "test", "sample", [], partial=True)
    coord.client.async_fetch_snapshot = AsyncMock(side_effect=[
        success, runtime.api.CainiaoResponseError("temporary"), failed, TimeoutError(),
        success, runtime.api.CainiaoAuthError("login"),
    ])
    now = [123.]
    monkeypatch.setattr(runtime.coordinator, "monotonic", lambda: now[0])
    await coord.async_config_entry_first_refresh()
    for delta in (300, 3200):
        now[0] += delta
        coord.data = await coord._async_update_data()
        assert coord.data.stale and coord.data.updated_at == success.updated_at
        assert coord.data.untracked_orders == success.untracked_orders
    now[0] += 101
    with pytest.raises(RuntimeError):
        await coord._async_update_data()
    assert not (await coord._async_update_data()).stale
    with pytest.raises(PermissionError):
        await coord._async_update_data()
    assert coord._jd_valid_until == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(("result", "expected"), [
    ("unsupported", "unsupported"), ("unavailable", "retry"), ("interrupted", "retry"),
    ("repeated", "retry"), ("login", "verify"), ("check", "verify"), ("redirect", "verify"),
    ("mismatch", "verify"), ("private exception", "retry"),
])
async def test_pdd_history_status_survives_background_update_without_extra_reads(runtime, monkeypatch, result, expected):
    coord = order_coord(runtime, "pdd")
    client = coord.client
    client._call = AsyncMock(return_value={"success": True, "result": {"count": 0}})
    rows = [{"orderSn": str(i), "orderStatusPrompt": "已取消"} for i in range(10)]
    client._orders = AsyncMock(side_effect=[[], [], rows])
    worker = MagicMock(return_value={"state": result})
    monkeypatch.setattr(runtime.providers, "_render_orders", worker)
    await coord.async_config_entry_first_refresh()
    before = coord.data
    await coord._history_task
    assert not before.partial and coord.data.partial
    assert before.counts == coord.data.counts
    assert (coord.data.pdd_recent_state, coord.data.pdd_history_state) == ("success", expected)
    assert "private" not in coord.data.warning
    assert client._orders.await_count == 3
    worker.assert_called_once()
    coord._stop_lookups()


@pytest.mark.asyncio
async def test_pdd_status_first_page_only_missing_recent_and_station_only(runtime):
    coord = order_coord(runtime, "pdd")
    client = coord.client
    client._call = AsyncMock(return_value={"success": True, "result": {"count": 0}})
    client._orders = AsyncMock(side_effect=[[], [], [], [], [], runtime.providers.CainiaoError("private")])
    first = await coord._async_update_data()
    assert (first.pdd_recent_state, first.pdd_history_state) == ("success", "complete")
    partial = await coord._async_update_data()
    assert (partial.pdd_recent_state, partial.pdd_history_state) == ("partial", "skipped")
    client._uid = None
    station = await coord._async_update_data()
    assert (station.pdd_recent_state, station.pdd_history_state) == ("station_only", "skipped")
    assert client._orders.await_count == 6
    assert coord._history_task is None
    coord._stop_lookups()


@pytest.mark.asyncio
async def test_pdd_status_is_scoped_sanitized_and_excluded_from_summary(runtime):
    accounts = {}
    for key in ("current", "old", "bad", "other"):
        snap = snapshot(runtime, key)
        snap.platform = "jd" if key == "other" else "pdd"
        snap.pdd_recent_state = "unexpected-secret" if key == "bad" else "success"
        snap.pdd_history_state = "unexpected-secret" if key == "bad" else "unsupported"
        accounts[key] = SimpleNamespace(data=snap, last_update_success=key != "old")
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: accounts}})
    conn = MagicMock()
    conn.user.is_admin = False
    await runtime.websocket.websocket_packages(hass, conn, {"id": 1})
    full = conn.send_result.call_args.args[1]
    rows = {a["entry_id"]: a for a in full["accounts"]}
    assert rows["current"]["pdd_recent_state"] == "success"
    assert rows["current"]["pdd_history_state"] == "unsupported"
    assert "unexpected-secret" not in json.dumps(full)
    for key in ("old", "bad", "other"):
        assert "pdd_history_state" not in rows[key] and "pdd_recent_state" not in rows[key]
    await runtime.websocket.websocket_packages(hass, conn, {"id": 2, "summary_only": True})
    summary = conn.send_result.call_args.args[1]
    assert summary["counts"] == full["counts"]
    assert "pdd_" not in json.dumps(summary)


@pytest.mark.asyncio
async def test_pdd_untracked_history_is_not_pending(runtime):
    snap = snapshot(runtime, "p", "in_transit")
    snap.platform = "pdd"
    snap.order_summary = {"pending": 1, "without_tracking": 2}
    snap.untracked_orders = [
        {"order_key": "o1", "title": "purchase", "kind": "pending_shipment"},
        {"order_key": "o2", "title": "closed", "kind": "order"},
    ]
    coord = SimpleNamespace(data=snap, last_update_success=True)
    hass = SimpleNamespace(data={runtime.DOMAIN: {runtime.DATA_COORDINATORS: {"p": coord}}})
    conn = MagicMock()
    await runtime.websocket.websocket_packages(hass, conn, {"id": 1, "summary_only": True})
    assert conn.send_result.call_args.args[1]["pending_orders"] == 1
    assert "closed" not in json.dumps(conn.send_result.call_args.args[1])


@pytest.mark.asyncio
async def test_startup_reauth_is_admin_only_and_respects_selected_accounts(runtime):
    entries = MagicMock()
    entries.flow.async_progress_by_handler.return_value = [
        {"context":{"source":"reauth", "entry_id":"unloaded"}, "data":{"private":"secret"}},
        {"context":{"source":"user", "entry_id":"extra"}},
    ]
    entries.async_get_entry.return_value = SimpleNamespace(
        title="Offline", disabled_by=None, data={"platform":"jd","cookie":"secret"}, domain=runtime.DOMAIN)
    hass = SimpleNamespace(data={runtime.DOMAIN:{}}, config_entries=entries)
    conn = MagicMock()
    async def get(**kwargs):
        await runtime.websocket.websocket_packages(hass, conn, {"id": 42, **kwargs})
        return conn.send_result.call_args.args[1]

    conn.user.is_admin = True
    result = await get()
    assert len(result["accounts"]) == 1 and not result["packages"]
    assert result["accounts"][0]["reauth"] and result["accounts"][0]["unavailable"]
    assert "secret" not in str(result)
    assert not (await get(entry_ids=["other"]))["accounts"]
    assert "unloaded" not in str(await get(summary_only=True))
    conn.user.is_admin = False
    assert not (await get())["accounts"]


@pytest.mark.asyncio
@pytest.mark.parametrize("manual", [False, True])
async def test_pdd_confirmed_station_event_updates_active_counts(runtime, monkeypatch, manual):
    pdd, clients, domain = paired_accounts(runtime, monkeypatch)
    row = pdd.data.parcels[0]
    row.canonical_status = runtime.models.ParcelStatus.IN_TRANSIT
    row.latest_event, row.raw_status, row.pickup_code = "待收货", "运输中", ""
    row.latest_time = "2026-12-11T09:00:00+08:00"
    detail = clients["cn"].async_shipping_detail.return_value
    detail["timeline"] = [
        runtime.models.TrackingEvent(text="已送达菜鸟驿站，请取件",time="2026-12-11T12:00:00+08:00"),
        runtime.models.TrackingEvent(text="已揽收",time="2026-12-11T08:00:00+08:00"),
    ]
    if manual:
        pdd.async_set_updated_data = MagicMock(side_effect=lambda value:setattr(pdd, "data", value))
        result = await pdd.async_timeline(row.parcel_id)
        assert result["timeline_source"] == "cainiao"
    else:
        assert await pdd.supplement.enrich(pdd.data, 2)
    new = pdd.data.parcels[0]
    assert pdd.data.counts["ready_for_pickup"] == 1 and not pdd.data.counts["in_transit"]
    assert new.source=="pdd" and not new.pickup_code and new.title==row.title
    assert new.parcel_id == row.parcel_id and new.timeline_source == "cainiao"


@pytest.mark.asyncio
@pytest.mark.parametrize("status,event,stamp", [
    ("delivered", "已送达菜鸟驿站，请取件", "2026-12-14"),
    ("in_transit", "已送达菜鸟驿站，请取件", "2026-12-10"),
    ("out_for_delivery", "正在派送，预计送达驿站", "2026-12-14"),
    ("in_transit", "到达分拨中心", "2026-12-14"),
    ("in_transit", "驿站尚未入库，请勿前往", "2026-12-14"),
    ("in_transit", "已送达菜鸟驿站，请取件", ""),
    ("in_transit", "已在驿站完成取件，您已取件", "2026-12-14"),
])
async def test_pdd_no_false_station_promotion(runtime,monkeypatch,status,event,stamp):
    pdd,clients,_=paired_accounts(runtime,monkeypatch)
    row=pdd.data.parcels[0]
    row.canonical_status=runtime.models.ParcelStatus(status)
    row.latest_event, row.latest_time, row.pickup_code = "待收货","2026-12-13",""
    clients["cn"].async_shipping_detail.return_value["timeline"]=[runtime.models.TrackingEvent(text=event,time=stamp)]
    await pdd.supplement.enrich(pdd.data,1)
    assert not pdd.data.counts["ready_for_pickup"] and not row.pickup_code
    assert row.canonical_status.value==status



def test_dedup_prefers_waiting_record_with_code_without_transferring_ownership(runtime):
    base = {"tracking_number": "DEMO12345678", "canonical_status": "ready_for_pickup"}
    a = dict(base, _entry_id="a", timeline=[{}, {}, {}])
    b = dict(base, _entry_id="b", pickup_code="A-43")
    for rows in ([a, b], [b, a]):
        winner, = runtime.websocket._deduplicate([r.copy() for r in rows])
        assert winner["entry_id"] == "b" and winner["pickup_code"] == "A-43"
        closed, = runtime.websocket._deduplicate([dict(a, canonical_status="picked_up"), b.copy()])
        assert not closed.get("pickup_code") and closed["entry_id"] == "a"


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["taobao", "cainiao"])
async def test_waiting_detail_no_timeline_can_supply_code_to_same_snapshot_only(runtime, platform):
    entry = SimpleNamespace(title="demo", data={"platform": platform, "cookie": "unb=demo"},
                            options={}, async_on_unload=MagicMock())
    coord = runtime.GuoTraceCoordinator(SimpleNamespace(), entry)
    coord.data = snapshot(runtime, "current", "ready_for_pickup")
    coord.async_set_updated_data = MagicMock(side_effect=lambda data: setattr(coord, "data", data))
    p = coord.data.parcels[0]
    p.source, p.raw_status, p.pickup_code = platform, "待取件", ""
    client = getattr(coord.client, "_cainiao", coord.client)
    client._async_detail = AsyncMock(return_value={"mail_no": p.tracking_number, "pickup_code": "B-842"})
    result = await coord.async_timeline(p.parcel_id)
    assert result["pickup_available"] and "B-842" not in str(result)
    assert coord.data.parcels[0].as_dict()["pickup_code"] == "B-842"


@pytest.mark.asyncio
async def test_pdd_history_ref_retained_for_station_duplicate(runtime):
    pdd = runtime.providers.PinduoduoClient(None, {"cookie": "PDDAccessToken=demo; pdd_user_id=2"})
    tracking = "TEST12345678"
    pdd._orders = AsyncMock(return_value=[])
    pdd._call = AsyncMock(side_effect=[
        {"success": True, "result": {"combine_list": [{"list": [{"tracking_number": tracking}]}]}},
        {}, {"data": {"result": {"shipping": {"tracking_number": tracking, "track_list": [
            {"track_info": "second account trace"}]}}}},
    ])
    snap = await pdd.async_fetch_snapshot("sample", detail_limit=0)
    row = {"trackingNumber": tracking, "orderSn": "123-456", "shippingTime": "1720000000"}
    records = pdd._index_orders([row], "sample")
    ref = runtime.providers._OrderLookup.from_row(row)
    pdd.accept_history("complete", 2, records, {pdd._order_key(row): ref})
    assert len(pdd.with_history(snap).parcels) == 1
    assert (await pdd.async_timeline(tracking))[0].text == "second account trace"
    assert pdd._call.call_args.args[1]["order_sn"] == "123-456"


def test_094_newer_station_beats_old_signature_not_recipient_collection(runtime):
    row = {"tracking_number":"SAMPLE123456","canonical_status":"ready_for_pickup","latest_time":"2026-12-14 10:00:00"}
    other = {"tracking_number":"SAMPLE123456","canonical_status":"delivered","latest_time":"2026-12-14 08:00:00"}
    assert runtime.websocket._prefer_row(row,other)
    assert not runtime.websocket._prefer_row(other,row)
    assert not runtime.websocket._prefer_row(row,{**other, "canonical_status":"picked_up"})
    assert not runtime.websocket._prefer_row(row,{**other, "latest_time":"2026-12-14 12:00:00"})


@pytest.mark.asyncio
async def test_094_dated_pdd_finish_and_undated_evidence(runtime):
    m = runtime.models
    parcel = snapshot(runtime, "demo", "ready_for_pickup").parcels[0]
    parcel.source = "pdd"
    parcel.latest_time = "2026-12-14 09:00:00"
    resolve = runtime.coordinator.station_arrival
    assert resolve(parcel,[m.TrackingEvent(text="已签收",time="2026-12-14 10:00:00")]) is None
    assert resolve(parcel,[m.TrackingEvent(text="本人已签收")]) is None
    assert resolve(parcel,[m.TrackingEvent(text="本人已签收",time="2026-12-12")]) is None
    updated = resolve(parcel,[m.TrackingEvent(text="本人已签收",time="2026-12-14 11:00:00")])
    assert updated.canonical_status.value == "delivered" and not updated.pickup_code


@pytest.mark.asyncio
async def test_094_jd_last_verified_rotation_is_persisted(runtime):
    c=order_coord(runtime,"jd")
    c.hass.config_entries=MagicMock()
    c.client._cookie="thor=rotated; pin=demo"
    runtime.GuoTraceCoordinator._save_credentials(c)
    data=c.hass.config_entries.async_update_entry.call_args.kwargs["data"]
    assert data.get("jd_last_rotation") and data["cookie"]==c.client._cookie


@pytest.fixture
def sensor_module(runtime, monkeypatch):
    from dataclasses import dataclass

    @dataclass(frozen=True, kw_only=True)
    class Description:
        key: str
        translation_key: str
        icon: str
        device_class: str = ""
        entity_category: str = ""

    class Entity:
        def __init__(self, coordinator):
            self.coordinator = coordinator
            self.hass = coordinator.hass
            self.async_write_ha_state = MagicMock()

    monkeypatch.setitem(sys.modules, "homeassistant.components.sensor", SimpleNamespace(
        SensorEntity=type("SensorEntity", (), {}), SensorEntityDescription=Description,
        SensorDeviceClass=SimpleNamespace(TIMESTAMP="timestamp"),
    ))
    monkeypatch.setitem(sys.modules, "homeassistant.helpers.entity_platform",
                        SimpleNamespace(AddConfigEntryEntitiesCallback=object))
    monkeypatch.setitem(sys.modules, "homeassistant.const",
                        SimpleNamespace(EntityCategory=SimpleNamespace(DIAGNOSTIC="diagnostic")))
    monkeypatch.setitem(sys.modules, f"{runtime.__name__}.entity", SimpleNamespace(GuoTraceEntity=Entity))
    monkeypatch.setattr(sys.modules["homeassistant.core"], "callback", lambda f: f, raising=False)
    return import_module(f"{runtime.__name__}.sensor")


def test_account_details_contract(runtime, sensor_module):
    m = runtime.models
    s = sensor_module
    parcels = [
        m.Parcel("demo", "Account", f"EXAMPLE{i:08}", canonical_status=status, title="item name",
                 latest_event="event text", latest_location="private place", carrier="Carrier",
                 order_key=f"order{i}", image_url="https://example.org/photo.jpg?token=secret",
                 pickup_code="example-code", timeline=[m.TrackingEvent(time="12:00", text="timeline text")])
        for i, status in enumerate(m.ParcelStatus)
    ]
    parcels.append(replace(parcels[0], tracking_number="LINKED000", account_scope="linked"))
    orders = [
        {"kind": "pending_shipment", "order_key": "new", "title": "pending", "cookie": "secret"},
        {"kind": "pending_shipment", "order_key": "new"},
        {"kind": "pending_shipment", "order_key": "order0"},
        {"kind": "order", "order_key": "old", "title": "no tracking"},
        {"kind": "order", "account_scope": "linked", "order_key": "related"},
    ]
    data = m.ParcelSnapshot("demo", "Account", parcels, "2026-01-01T08:00:00Z", untracked_orders=orders)
    entry = SimpleNamespace(entry_id="account", data={"cookie": "secret"}, options={}, async_on_unload=MagicMock())
    visibility = SimpleNamespace(hidden=frozenset())
    bus = MagicMock()
    hass = SimpleNamespace(data={"guotrace": {s.DATA_VISIBILITY: visibility}}, bus=bus)
    coord = entry.runtime_data = SimpleNamespace(hass=hass, entry=entry, data=data)
    hass.data["guotrace"][s.DATA_COORDINATORS] = {"account": coord}
    entry.options["parcel_attributes"] = "full"
    entities = []
    asyncio.run(s.async_setup_entry(hass, entry, entities.extend))
    sensors = {e.entity_description.key: e for e in entities}
    assert len(sensors) == 10
    assert sensors["active"].native_value == 4
    assert sensors["completed"].native_value == 2
    assert sensors["exception"].native_value == 3
    for key, entity in sensors.items():
        attrs = entity.extra_state_attributes
        if key == "last_update":
            assert "parcels" not in attrs
            continue
        assert attrs["parcel_count"] == len(attrs["parcels"]) == entity.native_value
        assert attrs["hidden_count"] == 0 and attrs["parcel_schema"] == 1
        assert "secret" not in json.dumps(attrs) and "order_key" not in json.dumps(attrs)
        assert not any(row["tracking_number"] == "LINKED000" for row in attrs["parcels"])
        for row in attrs["parcels"]:
            assert row["timeline"][0]["text"] == "timeline text"
            assert row["image_url"] == "https://example.org/photo.jpg"
            assert bool(row["pickup_code"]) == (row["canonical_status"] == "ready_for_pickup")
        assert {"parcels", "untracked_orders"} <= entity._unrecorded_attributes
    transit = sensors["in_transit"]
    assert [r["canonical_status"] for r in transit.extra_state_attributes["parcels"]] == ["in_transit"]
    total = sensors["total"]
    assert total.extra_state_attributes["untracked_count"] == 2
    assert sensors["pending_shipment"].extra_state_attributes["untracked_count"] == 1
    entry.options["include_other_scopes"] = True
    assert total.native_value == total.extra_state_attributes["parcel_count"] == 11
    visibility.hidden = frozenset({s.shipment_key(parcels[1]), "order0", "new"})
    bus.async_listen.call_args.args[1](None)
    transit.async_write_ha_state.assert_called_once()
    assert transit.extra_state_attributes["parcels"] == [] and transit.native_value == 1
    assert transit.extra_state_attributes["hidden_count"] == 1
    assert sensors["pending_shipment"].extra_state_attributes["untracked_orders"] == []
    visibility.hidden = frozenset()
    assert len(transit.extra_state_attributes["parcels"]) == 1
    entry.options["parcel_attributes"] = "masked"
    masked = json.dumps(total.extra_state_attributes)
    for token in ("item name", "private place", "timeline text", "example-code", "event text",
                  "tracking_number\": \"EXAMPLE", "EXAMPLE00000001", "no tracking", "secret"):
        assert token not in masked
    for option in ("counts", "invalid", None):
        entry.options["parcel_attributes"] = option
        assert "parcels" not in total.extra_state_attributes
    entry.options["parcel_attributes"] = "full"
    coord.data = replace(data, parcels=[replace(parcels[1], canonical_status=m.ParcelStatus.DELIVERED)])
    assert transit.extra_state_attributes["parcels"] == [] and transit.native_value == 0
    assert sensors["completed"].native_value == 1
    coord.data = replace(data, parcels=[replace(parcels[3], pickup_withheld=True)])
    assert total.extra_state_attributes["parcels"][0]["pickup_code"] == ""
    coord.data = replace(data, parcels=[replace(parcels[1], tracking_number=str(i)) for i in range(650)])
    assert len(transit.extra_state_attributes["parcels"]) == 650
    cache = MagicMock(service="test")
    cache.cached.return_value = {"carrier": "Test", "timeline_source": "test", "timeline": [{"text": "cached"}]}
    hass.data["guotrace"][s.DATA_COURIER] = cache
    coord.data = replace(data, parcels=[replace(parcels[1], timeline=[])])
    assert transit.extra_state_attributes["parcels"][0]["timeline"][0]["text"] == "cached"
    cache.resolve.assert_not_called()
    cache.cached.return_value = None
    bus.async_listen.call_args.args[1](None)
    assert transit.extra_state_attributes["parcels"][0]["timeline"] == []
    coord.data = None
    assert total.extra_state_attributes == {} and total.native_value is None


@pytest.mark.parametrize("mode", ["counts", "masked", "full"])
def test_hidden_pickup_sensor_opt_in_and_restore(runtime, sensor_module, mode):
    m, s = runtime.models, sensor_module
    p = m.Parcel("demo", "test", "SAMPLE123456", order_key="order",
                 canonical_status=m.ParcelStatus.READY_FOR_PICKUP, pickup_code="X-123")
    data = m.ParcelSnapshot("demo", "test", [p, replace(p, tracking_number="OTHER7890",
                            order_key="linked", account_scope="linked")], "2026-01-01T08:00:00Z")
    entry = SimpleNamespace(entry_id="account", data={}, async_on_unload=MagicMock(),
                            options={"parcel_attributes": mode, "exclude_hidden": True})
    visibility = SimpleNamespace(hidden=frozenset())
    hass = SimpleNamespace(data={"guotrace": {s.DATA_VISIBILITY: visibility}}, bus=MagicMock())
    coord = entry.runtime_data = SimpleNamespace(hass=hass, entry=entry, data=data)
    hass.data["guotrace"][s.DATA_COORDINATORS] = {"account": coord}
    entities = []
    asyncio.run(s.async_setup_entry(hass, entry, entities.extend))
    sensors = {e.entity_description.key: e for e in entities}
    ready = sensors["ready_for_pickup"]
    assert ready.native_value == 1
    for hidden in (s.shipment_key(p), "order"):
        visibility.hidden = frozenset({hidden})
        hass.bus.async_listen.call_args.args[1](None)
        assert ready.native_value == sensors["active"].native_value == sensors["total"].native_value == 0
        assert ready.extra_state_attributes["exclude_hidden"]
        assert "X-123" not in str(ready.extra_state_attributes)
        if mode == "counts":
            assert "parcels" not in ready.extra_state_attributes
        else:
            assert ready.extra_state_attributes["hidden_count"] == 1
        visibility.hidden = frozenset()
        hass.bus.async_listen.call_args.args[1](None)
        assert ready.native_value == 1
    entry.options["include_other_scopes"] = True
    assert ready.native_value == 2
    entry.options["exclude_hidden"] = False
    visibility.hidden = frozenset({s.shipment_key(p)})
    assert ready.native_value == 2


@pytest.mark.asyncio
async def test_pdd_manual_refresh_replaces_relay_and_retains_own_code(runtime, monkeypatch):
    pdd, clients, _ = paired_accounts(runtime, monkeypatch)
    client = runtime.providers.PinduoduoClient(None, {"cookie":"PDDAccessToken=demo; pdd_user_id=12"})
    pdd.client = client
    pdd._save_credentials = MagicMock()
    pdd.async_set_updated_data = MagicMock(side_effect=lambda value:setattr(pdd,"data",value))
    order = {"orderSn":"100000-200000","trackingNumber":"TEST12345678","orderStatusPrompt":"待收货"}
    client._station_groups = AsyncMock(return_value=[])
    client._orders = AsyncMock(side_effect=lambda tab: [order] if tab == 3 else [])
    pdd.data = await client.async_fetch_snapshot("demo",detail_limit=0)
    pdd._recent_snapshot = pdd.data
    parcel = pdd.data.parcels[0]
    parcel.timeline_source = "cainiao"
    parcel.timeline = [runtime.models.TrackingEvent(text="待取件"),runtime.models.TrackingEvent(text="运输中")]
    parcel.refresh_status()
    assert parcel.canonical_status.value == "ready_for_pickup"
    new = runtime.models.TrackingEvent(text="已到驿站，请及时取件",time="2026-12-15 11:00:00")
    direct = replace(parcel,timeline=[new],timeline_source="",pickup_code="B-345",pickup_station="测试站")
    client.async_order_shipment = AsyncMock(return_value=direct)
    response = await pdd.async_timeline(parcel.parcel_id)
    assert response["pickup_available"] and response["timeline_source"]=="pdd"
    assert "B-345" not in str(response) and "100000-200000" not in str(response)
    assert pdd.data.parcels[0].pickup_code == pdd._recent_snapshot.parcels[0].pickup_code == "B-345"
    assert pdd.data.counts["ready_for_pickup"]==1
    assert await pdd.async_timeline(parcel.parcel_id)==response
    client.async_order_shipment.assert_awaited_once()
    clients["cn"].async_shipping_detail.assert_not_awaited()


@pytest.mark.asyncio
async def test_personal_pickups_are_private_versioned_and_expire(runtime):
    desk = runtime.Organizer(None)
    store = desk._store
    store.async_load = AsyncMock(side_effect=lambda: store.async_save.call_args.args[0])
    store.async_save = AsyncMock()
    save = {"action": "save", "ticket": "Z-12-34", "station": "测试站", "tracking": "DEMO123456"}
    for invalid in ("?", "01234567890", "DEMO123456", "A-**", "登录验证码"):
        with pytest.raises(ValueError):
            await desk.async_change("a", {**save, "ticket": invalid})
    saved = await desk.async_change("a", save)
    assert not desk.personal("b")["items"]
    assert await desk.async_change("a", save) is None
    with pytest.raises(ValueError):
        await desk.async_change("a", {**save, "revision": saved["revision"]})
    result = await desk.async_change("a", dict(action="alias", label="楼下", keyword="测试",
                                            revision=saved["revision"]))
    loaded = runtime.Organizer(None)
    await loaded.async_load()
    assert loaded.personal("a") == result and not loaded.personal("b")["aliases"]
    key = saved["items"][0]["key"]
    for action in ("done", "undo", "delete"):
        result = await loaded.async_change("a", dict(action=action, key=key, revision=result["revision"]))
        if action != "delete":
            assert result["items"][0]["done"] == (action == "done")
    assert not result["items"]
    await loaded.async_change("b", save)
    for person in loaded.people.values():
        for row in person["items"]:
            row["updated"] = "2001-01-01T00:00:00Z"
    assert not loaded.personal("b")["items"]


@pytest.mark.asyncio
async def test_collection_is_admin_only_shared_reversible_and_persistent(runtime, sensor_module):
    s = sensor_module
    data = snapshot(runtime, "test", "ready_for_pickup")
    entry = SimpleNamespace(entry_id="one", data={}, options={"parcel_attributes": "full"},
                            async_on_unload=MagicMock())
    domain = {s.DATA_VISIBILITY: SimpleNamespace(hidden=frozenset())}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    coord = entry.runtime_data = SimpleNamespace(hass=hass, entry=entry, data=data, last_update_success=True)
    domain[s.DATA_COORDINATORS] = {"one": coord}
    desk = domain[runtime.DATA_ORGANIZER] = runtime.Organizer(hass)
    desk._store.async_save = AsyncMock()
    desk._store.async_load = AsyncMock(side_effect=lambda: desk._store.async_save.call_args.args[0])
    entities = []
    await s.async_setup_entry(hass, entry, entities.extend)
    sensors = {e.entity_description.key: e for e in entities}
    ready = sensors["ready_for_pickup"]
    assert ready.native_value == 1
    conn = MagicMock()
    conn.user.id = "user"
    conn.user.is_admin = False
    row = data.parcels[0]
    msg = dict(id=1, entry_id="one", parcel_id=row.parcel_id, undo=False, expected="")
    ws = runtime.websocket
    await ws.websocket_collection(hass, conn, msg)
    assert conn.send_error.call_args.args[1] == "unauthorized" and not desk.collected
    conn.user.is_admin = True
    await ws.websocket_collection(hass, conn, msg)
    assert desk.is_collected(row)
    assert ready.native_value == sensors["active"].native_value == 0
    assert sensors["completed"].native_value == 1
    assert not ready.extra_state_attributes["parcels"]
    assert data.parcels[0].pickup_code and data.counts["ready_for_pickup"] == 1
    await ws.websocket_packages(hass, conn, {"id": 2})
    shown = conn.send_result.call_args.args[1]["packages"][0]
    assert shown["canonical_status"] == "picked_up" and not shown["pickup_code"]
    await ws.websocket_collection(hass, conn, msg)
    assert conn.send_error.call_args.args[1] == "conflict"
    await desk.async_load()
    await ws.websocket_collection(hass, conn, dict(msg, undo=True, expected=shown["manual_collection_at"]))
    assert not desk.collected and ready.native_value == 1


@pytest.mark.asyncio
async def test_adaptive_refresh_and_redacted_log(runtime, monkeypatch):
    pdd, _, _ = paired_accounts(runtime, monkeypatch)
    pdd.entry.options["adaptive_refresh"] = True
    pdd._fetch_snapshot = AsyncMock(return_value=pdd.data)
    for _ in range(17):
        await pdd._async_update_data()
    interval = runtime.coordinator.UPDATE_INTERVAL
    assert pdd.update_interval == 2 * interval and len(pdd.sync_log) == 16
    pdd._fetch_snapshot.return_value = snapshot(runtime, "test", "ready_for_pickup")
    await pdd._async_update_data()
    assert pdd.update_interval == interval and pdd.sync_log[0]["tickets"] == 1
    assert "private" not in str(pdd.sync_log)
    pdd._fetch_snapshot.side_effect = PermissionError("private")
    with pytest.raises(PermissionError):
        await pdd._async_update_data()
    assert pdd.sync_log[0]["outcome"] == "auth" and "private" not in str(pdd.sync_log)


@pytest.mark.asyncio
async def test_login_health_preserves_scope_and_recovers_after_failed_setup(runtime):
    coord = order_coord(runtime, "jd")
    domain = {runtime.DATA_COORDINATORS:{},runtime.visibility.DATA_VISIBILITY:SimpleNamespace(hidden=set())}
    hass = coord.hass
    hass.data[runtime.DOMAIN] = domain
    coord.entry.data.update(jd_backup_cookie="private",jd_last_rotation="2026-12-01T11:00:00+00:00")
    hass.config_entries = SimpleNamespace(async_entries=lambda domain:[coord.entry])
    conn = MagicMock()
    conn.user.is_admin = True

    async def result(**args):
        await runtime.websocket.websocket_packages(hass, conn, dict(id=1,**args))
        return conn.send_result.call_args.args[1]

    for error,kind in [(runtime.api.CainiaoAuthError,"auth"),(runtime.api.CainiaoVerificationRequired,"verify"),
                       (runtime.api.CainiaoRateLimitError,"limited"),(runtime.api.CainiaoConnectionError,"network")]:
        coord.client.async_fetch_snapshot = AsyncMock(side_effect=error("private"))
        with pytest.raises((RuntimeError, PermissionError)):
            await coord._async_update_data()
        data = await result()
        row = data["accounts"][0]
        assert row["login"]["state"] == kind and row["unavailable"] and row["login"]["standby"]
        assert row.get("reauth",False) == (kind in ("auth","verify"))
        assert "private" not in str(data) and "thor=" not in str(data)
        assert not (await result(entry_ids=["unrelated"]))["accounts"]
        assert "login" not in str(await result(summary_only=True))
    conn.user.is_admin = False
    assert not (await result())["accounts"]
    conn.user.is_admin = True
    coord.client.async_fetch_snapshot = AsyncMock(return_value=snapshot(runtime, "jd"))
    coord.data = await coord._async_update_data()
    domain[runtime.DATA_COORDINATORS][coord.entry.entry_id] = coord
    active = (await result())["accounts"][0]
    assert active["login"]["state"] == "success" and not active.get("reauth")
    assert active["login"]["version"] == runtime.websocket.VERSION
    for reason in ("renderer_unavailable", "hk_detail_redirect", "hk_no_waybill"):
        coord.data.jd_order_state = reason
        assert (await result())["accounts"][0]["login"]["order_state"] == reason
    coord.data.jd_order_state = "private user text"
    assert "order_state" not in (await result())["accounts"][0]["login"]
    conn.user.is_admin = False
    assert "login" not in (await result())["accounts"][0]


@pytest.mark.asyncio
async def test_jd_switch_and_renewal_have_separate_timestamps(runtime):
    c=order_coord(runtime,"jd")
    c.entry.data["jd_backup_cookie"]="pt_key=other; pt_pin=demo"
    c._saved_entry_data = dict(c.entry.data)
    c.hass.config_entries = MagicMock()
    c.client.switched = True
    c.client._cookie = c.entry.data["jd_backup_cookie"]
    runtime.GuoTraceCoordinator._save_credentials(c)
    data = c.hass.config_entries.async_update_entry.call_args.kwargs["data"]
    assert data["jd_last_switch"] and data["jd_last_rotation"] is None and not data["jd_backup_cookie"]
    assert data["cookie"] == c.client._cookie


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
async def test_separate_locker_receipt_updates_live_snapshot(runtime, platform):
    entry = SimpleNamespace(title="demo",data={"platform":platform,"cookie":"unb=demo"},
                            options={},async_on_unload=MagicMock())
    coordinator = runtime.GuoTraceCoordinator(SimpleNamespace(), entry)
    coordinator.data = snapshot(runtime, "current", "ready_for_pickup")
    coordinator.async_set_updated_data = MagicMock(side_effect=lambda v:setattr(coordinator, "data", v))
    parcel = coordinator.data.parcels[0]
    parcel.source = platform
    parcel.latest_time = parcel.signed_time = "2026-02-12T18:30:00+08:00"
    parcel.raw_status = "待取件"
    events = [
        runtime.models.TrackingEvent(time="2026-02-12T09:15:00+08:00",text="【自提柜】您的包裹已存放至【示例智能柜】"),
        runtime.models.TrackingEvent(time=parcel.latest_time,text="【自提柜】包裹已签收！如有问题请联系派件员，您的快递已经妥投，感谢使用。"),
    ]
    client = getattr(coordinator.client,"_cainiao",coordinator.client)
    client._async_detail = AsyncMock(return_value={"timeline":events})
    result = await coordinator.async_timeline(parcel.parcel_id)
    assert result["completion_status"]=="delivered" and not result.get("pickup_confirmed")
    assert coordinator.data.counts["ready_for_pickup"]==0 and coordinator.data.counts["completed"]==1
    assert not coordinator.data.parcels[0].pickup_code


@pytest.mark.asyncio
@pytest.mark.parametrize("reason", ["international_redirect", "hk_detail_redirect", "hk_no_waybill"])
async def test_jd_redirect_preserves_previous_time_warning_and_expiry(runtime, monkeypatch, reason):
    coord = order_coord(runtime, "jd")
    success = runtime.providers._snapshot("jd", "test", "sample", [])
    redirect = runtime.providers._snapshot("jd", "test", "sample", [], partial=True, warning="本次未核实")
    redirect.jd_order_state = reason
    coord.client.async_fetch_snapshot = AsyncMock(side_effect=[success, redirect, redirect])
    now = [1.]
    monkeypatch.setattr(runtime.coordinator, "monotonic", lambda: now[0])
    await coord.async_config_entry_first_refresh()
    now[0] += 60
    coord.data = await coord._async_update_data()
    assert coord.data.stale and coord.data.updated_at == success.updated_at
    assert coord.data.jd_order_state == reason
    assert "未核实" in coord.data.warning and "保留" in coord.data.warning
    now[0] += 3541
    fresh = await coord._async_update_data()
    assert not fresh.stale and fresh.partial and fresh.jd_order_state == reason


@pytest.mark.asyncio
async def test_jd_unknown_is_distinct_from_confirmed_empty(runtime, sensor_module):
    client = runtime.providers.WebOrderClient(None, "jd", {"cookie":"pin=demo; thor=test"})
    s = sensor_module
    coord = order_coord(runtime, "jd")
    sensors = {d.key:s.GuoTraceSensor(coord, coord.entry, d) for d in s.SENSORS}
    for state, rows, expected, code in [
        ("orders", [{"title":"demo","status":"待收货","codes":[]}], None, "no_waybill"),
        ("orders", [{"title":"demo","status":"等待发货","codes":[]}], 0, "orders"),
        ("empty", [], 0, "empty"),
    ]:
        coord.data = client._rendered_snapshot({"state":state,"rows":rows}, "demo")
        assert sensors["total"].native_value == expected
        assert sensors["last_update"].extra_state_attributes["jd_order_state"] == code
        assert "jd_order_state" not in sensors["total"].extra_state_attributes


@pytest.mark.parametrize("reverse", [True, False])
def test_combined_accounts_keep_route_when_status_source_changes(runtime, reverse):
    route = {
        "origin_city": "甲市", "destination_city": "丙市", "route_cities": ["甲市", "乙市"],
        "predicted_cities": ["丙市"], "estimated_delivery": "预计次日送达",
        "next_station_eta": "明早",
    }
    base = {"tracking_number": "TEST00123456", "canonical_status": "in_transit"}
    original = dict(base, _entry_id="route", source="cainiao", **route)
    better = dict(base, _entry_id="status", source="pdd", canonical_status="ready_for_pickup",
                  pickup_code="D-234", pickup_station="示例站")
    rows = [original, better]
    merged, = runtime.websocket._deduplicate([p.copy() for p in (rows[::-1] if reverse else rows)])
    assert merged["entry_id"] == "status" and merged["pickup_code"] == "D-234"
    assert {k: merged[k] for k in route} == route
    assert {r["entry_id"] for r in merged["linked_accounts"]} == {"status", "route"}
    single, = runtime.websocket._deduplicate([better.copy()])
    assert not set(route).intersection(single)
    separate = runtime.websocket._deduplicate([original.copy(), dict(better, tracking_number="OTHER0023456")])
    assert len(separate) == 2 and not set(route).intersection(separate[1])


@pytest.mark.asyncio
async def test_account_repair_does_not_duplicate_loaded_account_or_leak_flow(runtime):
    coord = order_coord(runtime, "jd")
    entry = coord.entry
    coord.data = snapshot(runtime, "jd")
    entries = MagicMock()
    entries.async_entries.return_value = [entry]
    entries.flow.async_progress_by_handler.return_value = [
        {"context": {"source": "reauth", "entry_id": entry.entry_id}, "data": {"cookie": "login-only"}},
        {"context": {"source": "reauth", "entry_id": "disabled"}},
    ]
    entries.async_get_entry.return_value = SimpleNamespace(disabled_by="user", domain=runtime.DOMAIN)
    domain = {runtime.DATA_COORDINATORS: {entry.entry_id: coord},
              "login_health": {entry.entry_id: ("success", "2026-12-10T12:00:00Z")}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, config_entries=entries)
    conn = MagicMock()
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(hass, conn, {"id":1})
    response = conn.send_result.call_args.args[1]
    account, = response["accounts"]
    assert account["reauth"] and account["stale"] and account["login"]["state"] == "auth"
    assert "login-only" not in str(response) and "disabled" not in str(response)
    entries.flow.async_progress_by_handler.assert_called_once_with(runtime.DOMAIN)
    conn.user.is_admin = False
    await runtime.websocket.websocket_packages(hass, conn, {"id":2})
    result = conn.send_result.call_args.args[1]
    assert "login" not in result["accounts"][0] and "reauth" not in result["revision"]
    entries.flow.async_progress_by_handler.assert_called_once_with(runtime.DOMAIN)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,exclude", [("counts", True), ("masked", True), ("full", True), ("full", False)])
async def test_late_hidden_order_link_updates_peer_sensors(runtime, sensor_module, mode, exclude):
    m, s = runtime.models, sensor_module
    source, peer = order_coord(runtime, "jd"), order_coord(runtime, "pdd")
    hass = source.hass
    hass.bus = MagicMock()
    peer.hass = hass
    peer.entry.entry_id = "peer"
    peer.entry.runtime_data = peer
    peer.entry.options.update(parcel_attributes=mode, exclude_hidden=exclude)
    hidden = SimpleNamespace(hidden=frozenset({"purchase"}))
    domain = {s.DATA_VISIBILITY: hidden, s.DATA_COORDINATORS: {"example": source, "peer": peer}}
    hass.data["guotrace"] = domain
    p = m.Parcel("demo", "peer", "SAMPLE123456", canonical_status=m.ParcelStatus.READY_FOR_PICKUP,
                 pickup_code="private")
    peer.data = m.ParcelSnapshot("demo", "peer", [p], "2026-01-01T08:00:00Z")
    peer.client.async_fetch_snapshot = AsyncMock()
    entities = []
    await s.async_setup_entry(hass, peer.entry, entities.extend)
    sensors = {e.entity_description.key:e for e in entities}
    ready = sensors["ready_for_pickup"]
    assert ready.native_value == 1
    assert ready.extra_state_attributes["parcel_attributes"] == mode
    callback = hass.bus.async_listen.call_args.args[1]
    hass.bus.async_fire.side_effect = lambda name,*args: callback(None) if name == s.EVENT_VISIBILITY else None
    source.data = m.ParcelSnapshot("demo", "origin", [replace(p, order_key="purchase")], "2026-01-01T08:10:00Z")
    source._emit_update_event()
    ready.async_write_ha_state.assert_called_once()
    assert ready.native_value == sensors["total"].native_value == (0 if exclude else 1)
    assert "private" not in str(ready.extra_state_attributes)
    if mode != "counts":
        assert ready.extra_state_attributes["hidden_count"] == 1
    source._emit_update_event()
    ready.async_write_ha_state.assert_called_once()
    source.data = replace(source.data, parcels=[])
    source._emit_update_event()
    assert ready.async_write_ha_state.call_count == 2 and ready.native_value == 1
    source.data = replace(source.data, parcels=[replace(p, order_key="purchase")])
    source._emit_update_event()
    hass.config_entries = SimpleNamespace(async_unload_platforms=AsyncMock(return_value=True))
    await runtime.async_unload_entry(hass, source.entry)
    assert ready.async_write_ha_state.call_count == 4 and ready.native_value == 1
    peer.client.async_fetch_snapshot.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("category", ["auth","verify","limited"])
async def test_jd_login_pause_survives_reload_without_provider_requests(runtime, category):
    first = order_coord(runtime,"jd")
    history = runtime.LoginHistory(first.hass)
    first.hass.data[runtime.DOMAIN] = {"login_history": history}
    def save(entry, data):
        entry.data=data
    first.hass.config_entries = SimpleNamespace(async_update_entry=save)
    failure = {"auth":runtime.api.CainiaoAuthError,"verify":runtime.api.CainiaoVerificationRequired,
               "limited":runtime.api.CainiaoRateLimitError}[category]
    first.client.async_fetch_snapshot = AsyncMock(side_effect=failure("sample"))
    for coord in (first,first):
        with pytest.raises(RuntimeError if category=="limited" else PermissionError):
            await coord._async_update_data()
    first.client.async_fetch_snapshot.assert_awaited_once()
    assert history.summary(first.entry.entry_id)["totals"] == {category: 1}
    assert len(first.sync_log) == 1
    assert first.hass.data[runtime.DOMAIN]["login_health"][first.entry.entry_id] == (
        category, first.sync_log[0]["at"]
    )
    assert first.entry.data.get("jd_retry_after" if category=="limited" else "jd_paused")
    next_coord=order_coord(runtime,"jd")
    next_coord.entry.data=dict(first.entry.data)
    next_coord._saved_entry_data = dict(next_coord.entry.data)
    domain = next_coord.hass.data[runtime.DOMAIN] = {"login_history": history}
    next_coord.client.async_fetch_snapshot=AsyncMock()
    with pytest.raises(RuntimeError if category=="limited" else PermissionError):
        await next_coord._async_update_data()
    next_coord.client.async_fetch_snapshot.assert_not_awaited()
    assert history.summary(first.entry.entry_id)["totals"] == {category: 1}
    assert not next_coord.sync_log
    rows = []
    next_coord.hass.config_entries = SimpleNamespace(async_entries=lambda _: [next_coord.entry])
    runtime.websocket._attach_logins(next_coord.hass, rows, None, [])
    assert rows[0]["login"]["state"] == category
    assert not rows[0]["login"]["checked"] and not domain.get("login_health")


@pytest.mark.asyncio
@pytest.mark.parametrize(("response", "expected"), [
    ({"islogin": 0}, "jd_login_required"),
    ({"islogin": 1, "pin": "private-other"}, "jd_account_mismatch"),
    ({"islogin": 0, "needVerify": 1}, "verify"),
])
async def test_jd_mobile_login_reasons_never_disclose_accounts(runtime, monkeypatch, response, expected):
    c = order_coord(runtime, "jd")
    c.entry.data["cookie"] = "pt_pin=demo; pt_key=sample"
    c._saved_entry_data = dict(c.entry.data)
    c.client = runtime.providers.WebOrderClient(None, "jd", c.entry.data)
    c.client._request_json = AsyncMock(return_value=(response, {}))
    c.hass.config_entries = SimpleNamespace(async_update_entry=lambda entry, data: setattr(entry, "data", data))
    history = runtime.LoginHistory(c.hass)
    c.hass.data[runtime.DOMAIN] = {"login_history": history}
    now = [1_800_000_000]
    monkeypatch.setattr(runtime.login_history, "time", lambda: now[0])
    history.add(c.entry.entry_id, "reauth", "reauth_ok")
    now[0] += 86400
    for _ in range(2):
        with pytest.raises(PermissionError):
            await c._async_update_data()
    c.client._request_json.assert_awaited_once()
    report = history.summary(c.entry.entry_id)
    assert report["totals"] == {"reauth_ok": 1, expected: 1}
    assert report.get("jd_login_after_config") == (1440 if expected == "jd_login_required" else None)
    assert "expiry_after_config" not in report
    assert "private" not in str(report) and "sample" not in str(report)


def test_jd_switch_resets_observation_interval(runtime):
    history = runtime.LoginHistory(SimpleNamespace())
    for event in ("reauth_ok", "switch", "jd_login_required"):
        history.add("example", "sync", event)
    report = history.summary("example")
    assert "jd_login_after_config" not in report
    assert report["totals"]["jd_login_required"] == 1


@pytest.mark.asyncio
async def test_jd_partial_verification_records_one_real_detail_event(runtime):
    c = order_coord(runtime, "jd")
    c.hass.config_entries = SimpleNamespace(async_update_entry=lambda entry, data: setattr(entry, "data", data))
    history = runtime.LoginHistory(c.hass)
    c.hass.data[runtime.DOMAIN] = {"login_history": history}
    data = runtime.providers._snapshot("jd", "demo", "sample", [], partial=True)
    data.jd_order_state = "verification"
    c.client.async_fetch_snapshot = AsyncMock(return_value=data)
    assert (await c._async_update_data()).partial
    with pytest.raises(PermissionError):
        await c._async_update_data()
    assert history.summary(c.entry.entry_id)["events"] == [
        {"stage": "detail", "outcome": "verify", "ago": 0, "count": 1}
    ]
    assert len(c.sync_log) == 1 and c.sync_log[0]["outcome"] == "partial"


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["list", "detail"])
async def test_hk_login_pause_retains_only_the_failed_page_after_reload(runtime, stage):
    coord = order_coord(runtime, "jd")
    coord.entry.data["jd_hk_cookie"] = "private-list"
    coord._saved_entry_data = dict(coord.entry.data)
    coord.hass.data[runtime.DOMAIN] = {runtime.DATA_COORDINATORS:{},
        runtime.visibility.DATA_VISIBILITY:SimpleNamespace(hidden=set())}
    coord.hass.config_entries = SimpleNamespace(
        async_update_entry=lambda entry, data: setattr(entry, "data", data),
        async_entries=lambda domain: [coord.entry],
    )
    failure = runtime.providers.JdPageLoginRequired(stage)
    coord.client.async_fetch_snapshot = AsyncMock(side_effect=failure)
    for _ in range(2):
        with pytest.raises(PermissionError):
            await coord._async_update_data()
    coord.client.async_fetch_snapshot.assert_awaited_once()
    assert coord.entry.data["jd_pause_page"] == f"hk_{stage}_login"
    conn = MagicMock()
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(coord.hass, conn, {"id":1})
    row = conn.send_result.call_args.args[1]["accounts"][0]
    assert row["login"]["order_state"] == f"hk_{stage}_login" and row["reauth"]
    assert "private-list" not in str(row)
    assert ("尚未读取" in row["warning"]) == (stage == "list")
    assert ("我的运单" in row["warning"]) == (stage == "list")


@pytest.mark.asyncio
async def test_jd_standby_refresh_never_marks_primary_as_switched(runtime):
    c=order_coord(runtime,"jd")
    c.entry.data["jd_backup_cookie"]="pt_pin=demo; pt_key=before"
    c._saved_entry_data=dict(c.entry.data)
    c.hass.config_entries=MagicMock()
    c.client._backup_changed=True
    c.client._backup="pt_pin=demo; pt_key=next"
    runtime.GuoTraceCoordinator._save_credentials(c)
    data=c.hass.config_entries.async_update_entry.call_args.kwargs["data"]
    assert not data.get("jd_last_switch") and data["cookie"]==c.entry.data["cookie"]
    assert data["jd_backup_cookie"]==c.client._backup


@pytest.mark.asyncio
async def test_private_waybill_save_without_ticket_add_later_and_no_duplicates(runtime):
    desk = runtime.Organizer(None)
    desk._store.async_save = AsyncMock()
    desk._store.async_load = AsyncMock(side_effect=lambda: desk._store.async_save.call_args.args[0])
    for invalid in ("", "1234567", "TRACK****1234", "NAMEONLY", "https://example.invalid"):
        with pytest.raises(ValueError):
            await desk.async_change("a", {"action": "save", "tracking": invalid})
    data = {"action": "save", "tracking": "001234567890", "label": "示例"}
    state = await desk.async_change("a", data)
    row, = state["items"]
    assert row["tracking"] == data["tracking"] and not row["ticket"] and not desk.personal("b")["items"]
    with pytest.raises(ValueError):
        await desk.async_change("a", dict(data, revision=state["revision"], station="different"))
    edited = await desk.async_change("a", dict(data, revision=state["revision"], key=row["key"], ticket="1-2-3"))
    assert len(edited["items"]) == 1 and edited["items"][0]["ticket"] == "1-2-3"
    await desk.async_load()
    assert desk.personal("a") == edited


@pytest.mark.asyncio
async def test_personal_lookup_only_saved_admin_confirmed_and_not_shared(runtime, monkeypatch):
    ws = runtime.websocket
    domain = {runtime.DATA_COORDINATORS: {}}
    hass = SimpleNamespace(data={runtime.DOMAIN: domain}, bus=MagicMock())
    courier = domain[ws.DATA_COURIER] = runtime.courier.CourierFallback(hass)
    desk = domain[ws.DATA_ORGANIZER] = runtime.Organizer(hass)
    desk._store.async_save = AsyncMock()
    desk._store.async_load = AsyncMock(side_effect=lambda: desk._store.async_save.call_args.args[0])
    courier.settings = dict(service="kuaidi100", customer="demo", api_key="private-key", automatic=True)
    call = AsyncMock(return_value=[dict(time="2026-01-01", text="已揽件")])
    monkeypatch.setattr(runtime.courier, "query", call)
    conn = MagicMock()
    conn.user.id, conn.user.is_admin = "a", True

    async def send(**msg):
        conn.reset_mock()
        await ws.websocket_organizer(hass, conn, {"id": 1, **msg})
        if conn.send_error.called:
            return conn.send_error.call_args.args[1]
        return conn.send_result.call_args.args[1]

    row = await send(action="save", tracking="DEMO123456")
    assert row["courier"]["provider"] == "kuaidi100" and "private-key" not in json.dumps(row)
    msg = dict(action="lookup", key=row["items"][0]["key"], revision=row["revision"],
               carrier="zhongtong", provider="kuaidi100")
    conn.user.id = "other"
    assert await send(**msg) == "conflict"
    conn.user.id, conn.user.is_admin = "a", False
    assert "courier" not in await send(action="get")
    assert await send(**msg) == "not_allowed"
    conn.user.is_admin = True
    for args in (dict(provider="kdniao"), dict(carrier="fake"), dict(provider="")):
        assert (await send(**{**msg, **args}))["state"] == "unavailable"
    assert await send(**dict(msg, revision="invalid")) == "conflict"
    existing = snapshot(runtime, "acct")
    existing.parcels[0].tracking_number = "DEMO123456"
    domain[runtime.DATA_COORDINATORS]["acct"] = SimpleNamespace(data=existing)
    assert (await send(**msg))["state"] == "not_eligible"
    domain[runtime.DATA_COORDINATORS].clear()
    domain[ws.DATA_VISIBILITY] = SimpleNamespace(hidden={ws.shipment_key(existing.parcels[0])})
    assert (await send(**msg))["state"] == "not_eligible"
    domain.pop(ws.DATA_VISIBILITY)
    call.assert_not_awaited()
    assert (await send(**msg, tracking="SPOOF000123"))["state"] == "ready"
    call.assert_awaited_once_with("kuaidi100", "demo", "private-key", "zhongtong", "DEMO123456")
    assert (await send(**msg))["state"] == "busy"
    assert not courier.cache and not hass.bus.async_fire.called
    assert "已揽件" not in str(desk.personal("a"))

    async def deleted(*args):
        await desk.async_change("a", dict(action="delete", key=msg["key"], revision=msg["revision"]))
        return [{"text": "private"}]

    courier.next_request = 0
    call.side_effect = deleted
    assert await send(**msg) == {"state": "not_eligible"}
    assert not desk.personal("a")["items"]


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
async def test_token_refresh_waits_for_normal_sync_and_recovers(runtime, platform):
    c = order_coord(runtime, platform)
    c.hass.data[runtime.DOMAIN] = {runtime.DATA_COORDINATORS:{},
        runtime.visibility.DATA_VISIBILITY:SimpleNamespace(hidden=set())}
    c.hass.config_entries = SimpleNamespace(async_entries=lambda domain:[c.entry])
    c.client.async_fetch_snapshot = AsyncMock(side_effect=[
        runtime.api.CainiaoTokenError("private-data"), snapshot(runtime, "test")
    ])
    with pytest.raises(RuntimeError) as failed:
        await c._async_update_data()
    assert runtime.diagnostics._error_category(failed.value) == "token_refresh"
    assert "private-data" not in str(failed.value)
    assert c.sync_log[0]["outcome"] == "token_refresh" and c.sync_log[0]["total"] is None
    assert c.client.async_fetch_snapshot.await_count == 1
    c._save_credentials.assert_not_called()
    conn = MagicMock()
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(c.hass, conn, {"id":1})
    row = conn.send_result.call_args.args[1]["accounts"][0]
    assert row["login"]["state"] == "token_refresh" and not row["reauth"]
    assert "下次" in row["warning"] and "private-data" not in str(row)
    c.data = await c._async_update_data()
    assert c.sync_log[0]["outcome"] == "success"
    assert c.client.async_fetch_snapshot.await_count == 2
    c._save_credentials.assert_called_once()
    c.client.async_timeline = AsyncMock(side_effect=runtime.api.CainiaoTokenError("private-data"))
    assert await c.async_timeline(c.data.parcels[0].parcel_id) == {"state":"token_refresh"}


@pytest.mark.asyncio
@pytest.mark.parametrize("exc, outcome", [
    ("CainiaoSessionExpired", "auth"), ("CainiaoAuthError", "auth"), ("CainiaoVerificationRequired", "verify"),
])
async def test_explicit_cainiao_denials_still_stop_sync(runtime, exc, outcome):
    c = order_coord(runtime, "cainiao")
    c.client.async_fetch_snapshot = AsyncMock(side_effect=getattr(runtime.api, exc)("rejected"))
    with pytest.raises(PermissionError):
        await c._async_update_data()
    assert c.sync_log[0]["outcome"] == outcome
    c._save_credentials.assert_not_called()


@pytest.mark.asyncio
async def test_login_history_persistence_time_limits_and_redaction(runtime, monkeypatch):
    module = runtime.login_history
    now = [30000000]
    monkeypatch.setattr(module, "time", lambda: 60 * now[0])
    hist = module.LoginHistory(MagicMock())
    hist.add("private-entry", "reauth", "reauth_ok")
    now[0] += 5
    hist.add("private-entry", "list", "token_refresh")
    hist.add("other", "list", "network")
    for stage, result in [("list", "raw-error"), ("leak", "auth"), ([], "auth"), ("list", {})]:
        hist.add("private-entry", stage, result)
    now[0] += 15
    hist.add("private-entry", "sync", "success")
    now[0] += 1420
    hist.add("private-entry", "list", "session_expired")
    saved = hist.store.async_delay_save.call_args.args[0]()
    assert not any(token in json.dumps(saved) for token in ("private-entry", "raw-error", "leak", "other"))
    next(iter(saved.values())).extend([[now[0], "sync", "raw-error"], [now[0]+1, "list", "success"], None])
    fresh = module.LoginHistory(MagicMock())
    fresh.store.async_load = AsyncMock(return_value=saved)
    await fresh.async_load()
    log = fresh.summary("private-entry")
    assert log["recovered"] == 1 and log["last_recovery"] == 15 and log["expiry_after_config"] == 1440
    assert log["minutes"] == 1440 and log["last"]["token_refresh"] == 1435
    assert len(log["events"]) == 4 and "raw-error" not in str(fresh.rows)
    assert not any(s in str(log) for s in ("network", "private-entry", "30000000", *fresh.rows))
    fresh.remove("other")
    assert not fresh.summary("other") and len(fresh.rows) == 1
    now[0] += module.WINDOW
    assert not fresh.summary("private-entry")
    await fresh.prune()
    assert not fresh.rows and not fresh.store.async_delay_save.call_args.args[0]()


@pytest.mark.asyncio
async def test_login_history_bounded_and_memory_only_on_load_failure(runtime):
    hist = runtime.LoginHistory(MagicMock())
    hist.store.async_load = AsyncMock(side_effect=OSError("private"))
    await hist.async_load()
    for i in range(800):
        hist.add("a", "sync", "success" if i % 2 else "partial")
    hist.add("a", "sync", "success")
    log = hist.summary("a")
    assert not log["persistent"] and sum(log["totals"].values()) == 768
    assert len(log["events"]) == 24 and log["events"][0]["count"] == 2
    hist.store.async_delay_save.assert_not_called()
    for result in ("reauth_ok", "verify", "auth", "switch", "session_expired"):
        hist.add("b", "page", "token_refresh")
        hist.add("b", "sync", result)
        hist.add("b", "sync", "success")
    hist.add("b", "lookup", "token_refresh")
    hist.add("b", "sync", "success")
    assert hist.summary("b")["recovered"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "pdd"])
async def test_expired_login_account_recovery_hints_are_private(runtime, platform):
    c = order_coord(runtime, platform)
    history = runtime.LoginHistory(c.hass)
    c.hass.data[runtime.DOMAIN] = {runtime.DATA_COORDINATORS: {}, "login_history": history,
        runtime.visibility.DATA_VISIBILITY: SimpleNamespace(hidden=set())}
    c.hass.config_entries = SimpleNamespace(async_entries=lambda domain: [c.entry])
    c.entry.data.update(cookie="lgc=PRIVATE", account_id="original")
    c._saved_entry_data = dict(c.entry.data)
    c.client = SimpleNamespace(sync_stage="list",
        async_fetch_snapshot=AsyncMock(side_effect=runtime.api.CainiaoSessionExpired("PRIVATE")))
    with pytest.raises(PermissionError):
        await c._async_update_data()
    conn = MagicMock()
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(c.hass, conn, {"id": 1})
    row = conn.send_result.call_args.args[1]["accounts"][0]
    assert row["login"]["state"] == "auth" and row["reauth"]
    assert row["login"]["history"]["totals"] == {"session_expired": 1}
    assert ("含 unb" if platform == "cainiao" else "拼多多登录") in row["warning"]
    assert "PRIVATE" not in str(row)
    conn.user.is_admin = False
    await runtime.websocket.websocket_packages(c.hass, conn, {"id": 2})
    assert not conn.send_result.call_args.args[1]["accounts"]


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", ["cainiao", "taobao"])
async def test_login_history_admin_only_and_cookie_rotation(runtime, platform):
    c = order_coord(runtime, platform)
    hist = runtime.LoginHistory(c.hass)
    c.hass.data[runtime.DOMAIN] = {runtime.DATA_COORDINATORS: {}, "login_history": hist,
        runtime.visibility.DATA_VISIBILITY: SimpleNamespace(hidden=set())}
    c.hass.config_entries = SimpleNamespace(async_entries=lambda domain: [c.entry],
        async_update_entry=lambda entry, data: setattr(entry, "data", data))
    c.entry.data["cookie"] = "unb=demo; _m_h5_tk=private_1"
    c._saved_entry_data = dict(c.entry.data)
    c.client = SimpleNamespace(credential_updates={}, sync_stage="list",
        async_fetch_snapshot=AsyncMock(side_effect=runtime.api.CainiaoSessionExpired("private")))
    with pytest.raises(PermissionError):
        await c._async_update_data()
    for cookie in ("_m_h5_tk=private_1; unb=demo", "unb=demo; _m_h5_tk=private_2",
                   "unb=demo; _m_h5_tk=private_2; other=private"):
        c.client.credential_updates["cookie"] = cookie
        runtime.GuoTraceCoordinator._save_credentials(c)
    conn = MagicMock()
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(c.hass, conn, {"id": 1})
    log = conn.send_result.call_args.args[1]["accounts"][0]["login"]["history"]
    assert log["totals"] == {"session_expired": 1, "temporary_saved": 1, "fields_saved": 1}
    assert log["events"][-1]["stage"] == "list" and "private" not in str(log)
    conn.user.is_admin = False
    await runtime.websocket.websocket_packages(c.hass, conn, {"id": 2})
    assert "session_expired" not in str(conn.send_result.call_args.args[1])
    conn.user.is_admin = True
    await runtime.websocket.websocket_packages(c.hass, conn, {"id": 3, "entry_ids": ["other"]})
    assert "session_expired" not in str(conn.send_result.call_args.args[1])


@pytest.mark.asyncio
async def test_cainiao_last_rotation_requires_verified_login_field_update(runtime):
    c = order_coord(runtime, "cainiao")
    del c._save_credentials
    c.entry.data["cookie"] = "unb=test; cookie2=original"
    c._saved_entry_data = dict(c.entry.data)
    c.hass.config_entries = SimpleNamespace(async_update_entry=lambda entry, data: setattr(entry, "data", data))
    c.client = SimpleNamespace(credential_updates={"cookie":"unb=test; cookie2=original; _m_h5_tk=demo_1"})
    c._save_credentials()
    assert "cainiao_last_rotation" not in c.entry.data
    c.client.credential_updates = {"cookie":"unb=test; cookie2=updated; _m_h5_tk=demo_1"}
    c._save_credentials()
    stamp = c.entry.data["cainiao_last_rotation"]
    status = runtime.websocket._login_status(c.entry.entry_id,c.entry,{})
    assert status["cainiao_last_rotation"] == stamp and "cookie2" not in str(status)
    c.client.credential_updates = {"cookie":"unb=test; cookie2=updated; _m_h5_tk=demo_2"}
    c._save_credentials()
    assert c.entry.data["cainiao_last_rotation"] == stamp
