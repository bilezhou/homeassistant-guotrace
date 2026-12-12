"""Check blueprint inputs and render its templates with synthetic HA states."""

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
    assert BLUEPRINT["actions"] in definition["input"]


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
