"""Offline checks for the two isolated JD desktop pages and bounded reads."""

import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def reader(qr_login, monkeypatch):
    module = importlib.import_module(qr_login.__package__ + ".jd_render")
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None))
    return module


def test_host_only_cookie_scope_and_disposal(qr_login):
    page_type = importlib.import_module(qr_login.__package__ + ".browser").Page
    page = object.__new__(page_type)
    page.command = MagicMock(return_value={"browserContextId": "demo", "targetId": "tab", "sessionId": "page"})
    context = page.open_jd_isolated("order.jd.hk", {"sample": "test"})
    assert page.command.call_args.kwargs["cookies"] == [
        {"name":"sample", "value":"test", "secure":True, "url":"https://order.jd.hk/", "path":"/"}
    ]
    page.discard_jd_context(context)
    page.command.assert_called_with("Target.disposeBrowserContext", browserContextId="demo")
    with pytest.raises(ValueError):
        page.open_jd_isolated("untrusted.invalid", {})


@pytest.mark.parametrize("limit,expected", [(0,0), (1,1), (20,3)])
def test_jd_hk_bounded_read_and_separate_contexts(reader, limit, expected):
    page = MagicMock(deadline=45)
    listing = {"state":"links","ids":["invalid","123456","123456","123456?url=x","234567","345678","456789"]}
    row = {"state":"orders","row":{"codes":["DEMO987654"]}}
    page.view.side_effect = lambda script: listing if script == reader._HK_LIST else row
    result = reader.read_site(page, {"site":"hk_desktop","limit":limit,
                                    "cookies":{"demo":"details"},"hk_list":{"demo":"list"}})
    assert len(result.get("rows", [])) == expected
    if not limit:
        page.open_jd_isolated.assert_not_called()
        return
    opened = [c.args for c in page.open_jd_isolated.call_args_list]
    assert opened == [("order.jd.hk", {"demo":"list"})] + [("details.jd.com", {"demo":"details"})]*expected
    assert page.discard_jd_context.call_count == len(opened)
    assert [c.kwargs["url"] for c in page.command.call_args_list] == [
        "https://order.jd.hk/center/list.action",
        *["https://details.jd.com/normal/item.action?orderid="+i for i in ["123456","234567","345678"][:expected]],
    ]


@pytest.mark.parametrize("state", ["check","limited","login"])
def test_jd_hk_stops_at_first_challenge(reader, state):
    page = MagicMock(deadline=45)
    listing = {"state":"links","ids":["123456","234567"]}
    page.view.side_effect = [listing, listing] + [{"state":state}]*15
    expected = {"state":state}
    if state=="login":
        expected["stage"]="detail"
    assert reader.read_hk_orders(page, {"limit":3, "hk_list":{"demo":"a"}, "cookies":{"demo":"b"}}) == expected
    assert page.command.call_count == 2 and page.discard_jd_context.call_count == 2
    if state != "login":
        assert page.view.call_count == 3


def test_transient_login_during_normal_navigation_does_not_pause_the_account(reader):
    page = MagicMock(deadline=45)
    links = {"state":"links", "ids":["123456"]}
    order = {"state":"orders","row":{"codes":["DEMO123456"]}}
    transient = [{"state":"login"}]*4 + [{"state":"loading"}]
    page.view.side_effect = transient + [links,links] + transient + [order,order]
    result = reader.read_hk_orders(page, {"limit":3,"hk_list":{"demo":"a"},"cookies":{"demo":"b"}})
    assert result == {"state":"orders","rows":[order["row"]]}
    assert page.command.call_count == page.discard_jd_context.call_count == 2


def test_stable_list_login_is_distinct_from_detail_login(reader):
    page = MagicMock(deadline=45)
    page.view.return_value = {"state":"login"}
    result = reader.read_hk_orders(page, {"limit":3,"hk_list":{"demo":"a"},"cookies":{"demo":"b"}})
    assert result == {"state":"login","stage":"list"}
    assert page.command.call_count == page.discard_jd_context.call_count == 1


def test_last_single_login_frame_is_not_evidence_of_expiry(reader):
    page = MagicMock(deadline=45)
    page.view.side_effect = [{"state":"loading"},{"state":"login"}]
    assert reader._jd_page_result(page, "local", 2)=={"state":"incomplete"}


@pytest.mark.parametrize("state", ["check","limited"])
def test_challenge_during_passive_wait_stops_without_a_second_navigation(reader, state):
    page = MagicMock(deadline=45)
    page.view.side_effect = [{"state":"login"},{"state":state}]
    result = reader.read_hk_orders(page, {"limit":3,"hk_list":{"demo":"a"},"cookies":{"demo":"b"}})
    assert result == {"state":state}
    assert page.command.call_count == page.discard_jd_context.call_count == 1


def test_jd_hidden_or_incomplete_list_is_not_a_confirmed_empty_account(reader):
    page = MagicMock(deadline=45)
    page.view.return_value = {"state":"loading"}
    assert reader.read_hk_orders(page, {"limit":2, "hk_list":{"demo":"a"}, "cookies":{"demo":"b"}}) == {"state":"incomplete"}
    assert page.discard_jd_context.call_count == 1
