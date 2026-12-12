"""Optional smoke check in an environment with Home Assistant Core installed."""

import asyncio
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA, PLATFORM_SCHEMA
from homeassistant.components.blueprint.models import Blueprint, BlueprintInputs
from homeassistant.core import HomeAssistant
from homeassistant.util.yaml import load_yaml

from custom_components.guotrace import config_flow, diagnostics, sensor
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
    print("Integration imports and automation validation passed")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        asyncio.run(main(directory))
