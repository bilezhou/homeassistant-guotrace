"""Optional smoke check in an environment with Home Assistant Core installed."""

import asyncio
from importlib.metadata import version
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import voluptuous as vol
import yaml

from homeassistant import config_entries
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA, PLATFORM_SCHEMA
from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.util.yaml import load_yaml

from custom_components.guotrace import config_flow, diagnostics, sensor
from custom_components.guotrace.models import Parcel, ParcelSnapshot, ParcelStatus
from custom_components.guotrace.visibility import Visibility


async def main(directory: str) -> None:
    """Validate the real HA selectors and the expanded automation."""
    hass = HomeAssistant(directory)
    print("Home Assistant", version("homeassistant"))
    assert hass.config.config_dir == directory
    visibility = Visibility(hass)
    await visibility.async_load()
    assert not visibility.hidden
    sample = "a" * 64
    assert await visibility.async_change({sample}, True) == 1
    restored = Visibility(hass)
    await restored.async_load()
    assert restored.hidden == {sample}
    assert await restored.async_change({sample}, False) == 1
    assert diagnostics.async_get_config_entry_diagnostics and sensor.async_setup_entry
    assert issubclass(config_flow.GuoTraceOptionsFlow, config_entries.OptionsFlow)
    if hasattr(config_entries, "OptionsFlowWithReload"):
        assert issubclass(config_flow.GuoTraceOptionsFlow, config_entries.OptionsFlowWithReload)
    account = SimpleNamespace(entry_id="demo", disabled_by=None, title="Demo",
                              data={"platform": "cainiao"}, options={})
    selector_test = SimpleNamespace(
        config_entry=SimpleNamespace(data={"platform": "pdd"}, options={}),
        hass=SimpleNamespace(config_entries=SimpleNamespace(async_entries=lambda domain: [account])),
    )
    schema = vol.Schema(config_flow.GuoTraceOptionsFlow._lookup_options(selector_test))
    assert schema({}) == {"cainiao_entry_id": "off"}
    assert schema({"cainiao_entry_id": "demo"})["cainiao_entry_id"] == "demo"
    selector_test.config_entry.data["platform"] = "jd"
    assert config_flow.GuoTraceOptionsFlow._lookup_options(selector_test) == {}
    for platform in ("cainiao", "taobao"):
        entry = SimpleNamespace(data={"platform": platform}, entry_id="demo", options={})
        selector_test.config_entry = entry
        schema = vol.Schema(config_flow.GuoTraceOptionsFlow._lookup_options(selector_test))
        assert schema({}) == {"include_other_scopes": False}
        packages = [
            Parcel("demo", "demo", f"EXAMPLE{index:06}", account_scope=scope,
                   canonical_status=ParcelStatus.READY_FOR_PICKUP)
            for index, scope in enumerate(("linked", "uncertain"))
        ]
        snapshot = ParcelSnapshot("demo", "demo", packages, "2026-01-01T00:00:00Z", platform)
        coord = SimpleNamespace(hass=hass, entry=entry, data=snapshot, platform=platform, account_name="demo",
                                client=SimpleNamespace(account_id="demo"))
        for include in (False, True):
            entry.options = schema({"include_other_scopes": include})
            entities = {d.key: sensor.GuoTraceSensor(coord, entry, d) for d in sensor.SENSORS}
            for key in ("total", "active", "ready_for_pickup"):
                assert entities[key].native_value == (2 if include else 0)
            assert entities["completed"].native_value == 0
            attrs = entities["last_update"].extra_state_attributes
            assert attrs["sensor_scope"] == ("all" if include else "direct")
            assert attrs["scope_ready_for_pickup"] == {"direct": 0, "linked": 1, "uncertain": 1}
            assert "EXAMPLE" not in str(attrs)
            assert vol.Schema(config_flow.GuoTraceOptionsFlow._lookup_options(selector_test))({}) == entry.options
        # Check the public option values with real HA selectors and entities.
        selector_test.config_entry.title = "demo"
        selector_test.async_show_form = lambda **kw: kw
        selector_test._lookup_options = lambda: config_flow.GuoTraceOptionsFlow._lookup_options(selector_test)
        form = await config_flow.GuoTraceOptionsFlow.async_step_init(selector_test)
        assert form["data_schema"]({})["parcel_attributes"] == "counts"
        assert form["data_schema"]({})["adaptive_refresh"] is False
        entry.options = form["data_schema"]({"parcel_attributes": "full", "include_other_scopes": True})
        pickup = entities["ready_for_pickup"]
        attrs = pickup.extra_state_attributes
        assert len(attrs["parcels"]) == pickup.native_value == 2
        assert {r["tracking_number"] for r in attrs["parcels"]} == {p.tracking_number for p in packages}
        assert {"parcels", "untracked_orders"} <= pickup._unrecorded_attributes
        entry.options = form["data_schema"]({"parcel_attributes": "masked", "include_other_scopes": True})
        assert all("tracking_number" not in r for r in pickup.extra_state_attributes["parcels"])
    from custom_components.guotrace.courier import CourierFallback
    courier = CourierFallback(hass)
    hass.data.setdefault("guotrace", {})["courier"] = courier
    assert courier.service == "off"
    assert await courier.configure({"service": "kdniao", "customer": "example", "api_key": "demo-key"})
    mock = SimpleNamespace(hass=hass, async_show_form=lambda **kwargs: kwargs)
    api_form = await config_flow.GuoTraceOptionsFlow.async_step_courier(mock)
    defaults = api_form["data_schema"]({})
    assert defaults == {"service": "kdniao", "automatic": False}
    assert await courier.configure({"service": "off"})
    assert await courier.store.async_load() == {}
    path = Path("blueprints/automation/guotrace/pickup_reminder.yaml")
    blueprint = Blueprint(
        await asyncio.to_thread(load_yaml, str(path)),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    assert not blueprint.validate()
    for replacement in ({}, {"reminder_action": [{"action": "notify.example"}]}):
        inputs = BlueprintInputs(
            blueprint,
            {
                "use_blueprint": {
                    "path": "guotrace/pickup_reminder.yaml",
                    "input": {"pickup_sensor": "sensor.example", **replacement},
                }
            },
        )
        inputs.validate()
        config = PLATFORM_SCHEMA(inputs.async_substitute())
        assert config["triggers"][0]["entity_id"] in ("sensor.example", ["sensor.example"])
    path = path.with_name("parcel_updates.yaml")
    blueprint = Blueprint(
        await asyncio.to_thread(load_yaml, str(path)),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    assert not blueprint.validate()
    one, two, other = ("gt_" + letter * 24 for letter in "abc")
    changes = [
        {"id": one, "change": "status", "status": "ready_for_pickup", "milestone": "station"},
        {"id": two, "change": "progress", "status": "in_transit", "milestone": "arrived", "followed": True},
        {"id": other, "change": "new", "status": "ready_for_pickup", "milestone": "station", "followed": False},
    ]
    for overrides, expected in (
        ({}, ["station", "station"]),
        ({"watch_ids": one, "speakers": ["media_player.demo"]}, ["station"]),
        ({"watch_ids": two, "watch_mode": "status"}, []),
        ({"watch_ids": one + "，" + two, "watch_mode": "progress"}, ["station", "arrived"]),
        ({"watch_ids": two, "watch_mode": "progress", "reminder_action": []}, ["arrived"]),
        ({"watch_ids": "invalid"}, []),
        ({"watch_mode": "delivery"}, []),
        ({"watch_scope": "followed"}, []),
        ({"watch_scope": "followed", "watch_mode": "progress", "watch_ids": one,
          "channels": ["tts", "mobile", "mail"], "tts_engine": "tts.test",
          "tts_players": ["media_player.test"], "mobile_actions": "notify.mobile_app_demo",
          "mail_entities": ["notify.test"], "quiet_enabled": True}, ["arrived"]),
    ):
        inputs = BlueprintInputs(blueprint, {"use_blueprint": {
            "path": "guotrace/parcel_updates.yaml", "input": {"account": "test-account", **overrides}
        }})
        inputs.validate()
        cfg = PLATFORM_SCHEMA(inputs.async_substitute())
        assert cfg["triggers"][0]["event_data"]["entry_id"] == "test-account"
        values = cfg["variables"].async_render(hass, {"trigger": {"event": {"data": {"changes": changes}}}})
        assert values["matches"] == expected
        assert one not in values["parcel_message"]
        if not overrides:
            assert values["parcel_message"] == "2件快递到驿站了，请记得取件。"
    for mode, status in (("exception", "returned"), ("completed", "picked_up")):
        inputs = BlueprintInputs(blueprint, {"use_blueprint": {
            "path": "guotrace/parcel_updates.yaml",
            "input": {"account": "demo", "watch_scope": "followed", "watch_mode": mode},
        }})
        inputs.validate()
        cfg = PLATFORM_SCHEMA(inputs.async_substitute())
        batch = changes + [dict(changes[1], status=status, change="status", milestone=status)]
        values = cfg["variables"].async_render(hass, {"trigger": {"event": {"data": {"changes": batch}}}})
        assert values["matches"] == [status]
    guide = await asyncio.to_thread(Path("docs/automation.md").read_text, encoding="utf-8")
    examples = [yaml.safe_load(block) for block in re.findall(r"```yaml\n(.*?)```", guide, re.S)]
    assert len(examples) >= 4
    for example in examples:
        if "triggers" in example:
            PLATFORM_SCHEMA(example)
        else:
            cv.SCRIPT_SCHEMA([example])
    print("Integration imports and automation validation passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(main(directory))
