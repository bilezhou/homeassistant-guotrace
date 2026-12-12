"""Synthetic same-origin history reader tests. No login or network is needed."""

from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def reader():
    src = Path(__file__).resolve().parents[1] / "custom_components/guotrace/pdd_render.py"
    spec = spec_from_file_location("pdd_test", src)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    clock = iter(range(3000))
    module.time = SimpleNamespace(monotonic=lambda: next(clock) * .2, sleep=lambda _: None)
    return module


class Page:
    def __init__(self, reader, pages, uid="123"):
        self.reader = reader
        self.batches = iter(pages)
        self.uid = uid

    def attach(self):
        pass

    def view(self, code):
        if code == self.reader._STATUS:
            return {"state": "ready", "uid": self.uid, "tab": "0"}
        if code == self.reader._FIRST_PAGE:
            return {"uid": self.uid, "tab": "0", "orders": rows(0)}
        if "scrollBy" in code:
            self.moved = True
            return
        assert "scrollTo" in code
        batch = next(self.batches, None)
        if batch is not None:
            self.body = json.dumps({"orders": batch})
            self.on_event("Network.responseReceived", {
                "type": "XHR", "requestId": "q",
                "response": {"url": "https://mobile.yangkeduo.com" + self.reader._LIST, "status": 200},
            })
            self.on_event("Network.loadingFinished", {"requestId": "q"})

    def command(self, method, **params):
        if method == "Network.getResponseBody":
            return {"body": self.body}


def rows(start, n=10):
    return [{"order_sn": str(i), "other_field": "excluded"} for i in range(start, start + n)]


def test_read_through_end_and_merge_by_order_id(reader):
    page = Page(reader, [rows(i) for i in range(10, 210, 10)] + [rows(209, 3)])
    result = reader.read_site(page, {"uid": "123", "token": "demo"})
    assert result["state"] == "complete" and result["pages"] == 22
    assert len(result["rows"]) == 212 and "excluded" not in json.dumps(result)


def test_no_history_after_account_switch(reader):
    result = reader.read_site(Page(reader, [], "321"), {"uid": "123", "token": "demo"})
    assert result == {"state": "mismatch"}


@pytest.mark.parametrize(("batches", "state"), [
    ([rows(10), rows(10)], "repeated"),
    ([rows(10), rows(10, 2)], "repeated"),
    ([rows(10)], "interrupted"),
    ([rows(10), []], "complete"),
    ([rows(10), [{}]], "interrupted"),
])
def test_no_false_success_on_repeat_or_stall(reader, batches, state):
    result = reader.read_site(Page(reader, batches), {"uid": "123", "token": "demo"})
    assert result["state"] == state
    assert len(result["rows"]) == 20


def test_reenter_bottom_if_scroll_did_not_load_another_page(reader):
    page = Page(reader, [rows(10), None, rows(20, 4)])
    result = reader.read_site(page, {"uid": "123", "token": "demo"})
    assert page.moved
    assert result["state"] == "complete" and len(result["rows"]) == 24
