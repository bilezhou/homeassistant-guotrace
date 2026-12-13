"""Check blueprint inputs and render its templates with synthetic HA states."""

from datetime import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from jinja2 import Environment, StrictUndefined


class BlueprintLoader(yaml.SafeLoader):
    """Keep !input names for schema checks."""


BlueprintLoader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))
ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "blueprints/automation/guotrace/pickup_reminder.yaml"
BLUEPRINT = yaml.load(FILE.read_text(encoding="utf-8"), Loader=BlueprintLoader)


def test_inputs_and_source():
    definition = BLUEPRINT["blueprint"]
    assert definition["source_url"].endswith(FILE.relative_to(ROOT).as_posix())
    assert definition["domain"] == "automation"
    trigger = BLUEPRINT["triggers"][0]
    assert trigger["entity_id"] in definition["input"]
    assert "to" in trigger and trigger["to"] is None
    assert BLUEPRINT["actions"][-1]["sequence"] in definition["input"]


@pytest.mark.parametrize("filename", ["pickup_reminder.yaml", "parcel_updates.yaml"])
@pytest.mark.parametrize(("begin", "end", "at", "allowed"), [
    ("22:00", "07:00", "21:59", True),
    ("22:00", "07:00", "22:00", False),
    ("22:00", "07:00", "00:00", False),
    ("22:00", "07:00", "06:59", False),
    ("22:00", "07:00", "07:00", True),
    ("12:00", "13:00", "12:30", False),
    ("12:00", "13:00", "13:00", True),
    ("13:00", "13:00", "13:00", True),
])
def test_quiet_hours_at_trigger_and_dequeue(filename, begin, end, at, allowed):
    doc = yaml.load(FILE.with_name(filename).read_text(encoding="utf-8"), Loader=BlueprintLoader)
    assert doc["blueprint"]["input"]["quiet_hours"]["input"]["quiet_enabled"]["default"] is False
    condition = doc["conditions"][-1]
    assert condition in doc["actions"][:2]
    env = Environment(undefined=StrictUndefined)
    check = env.from_string(condition["value_template"])
    settings = dict(now=lambda: time.fromisoformat(at), today_at=time.fromisoformat,
                    quiet_start=begin, quiet_end=end)
    assert check.render(**settings, quiet_enabled=True).strip() == str(allowed)
    assert check.render(**settings, quiet_enabled=False).strip() == "True"


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [
        (None, "2", False),
        ("1", None, False),
        ("unknown", "2", False),
        ("unavailable", "3", False),
        ("2", "unavailable", False),
        ("1", "1", False),
        ("1", "0", False),
        ("0", "2", True),
        ("1", "2", True),
        ("2", "4", True),
    ],
)
def test_notification(before, after, expected):
    def state(value):
        return None if value is None else SimpleNamespace(state=value)

    trigger = SimpleNamespace(from_state=state(before), to_state=state(after))
    env = Environment(undefined=StrictUndefined)
    env.globals["is_number"] = str.isdecimal
    condition = env.from_string(BLUEPRINT["conditions"][0]["value_template"])
    assert condition.render(trigger=trigger) == str(expected)
    if expected:
        data = BLUEPRINT["blueprint"]["input"]["reminder_action"]["default"][0]["data"]
        message = env.from_string(data["message"]).render(trigger=trigger)
        assert message == f"新增 {int(after) - int(before)} 件待取，当前共 {after} 件。"
