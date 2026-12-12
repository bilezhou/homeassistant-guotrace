"""Regression coverage for Cainiao list pictures and provider boundaries."""

import importlib

import pytest


@pytest.fixture
def api(qr_login):
    return importlib.import_module(f"{qr_login.__package__}.api")


@pytest.mark.parametrize(
    "path", ["i3/1234/picture_!!12345.jpg", "i4/ABC-1.jpeg", "item_sample.png"]
)
def test_signed_package_has_image_without_detail_call(api, path):
    client = api.CainiaoClient(None, "userId=example")
    row = {
        "mailNo": "TEST0012345",
        "status": "SIGN",
        "packageItem": [{"itemPic": path}],
        "imageUrl": "https://example.invalid/placeholder.jpg",
    }
    parcel = client._parse_package(row, "test")
    assert parcel.canonical_status in api.COMPLETED_STATUSES
    assert parcel.as_dict()["image_url"] == "https://img.alicdn.com/bao/uploaded/" + path


def test_nested_picture_and_protocols(api):
    picture = {"itemPic": r"i2\/123\/photo.webp"}
    nested = {"guoguoBizPackInfoList": [{"packageItem": [picture]}]}
    assert api._find_image(nested, cainiao=True) == "https://img.alicdn.com/bao/uploaded/i2/123/photo.webp"
    assert api._find_image(nested) == ""
    picture["itemPic"] = "http://cbu01.alicdn.com/img/sample.jpg"
    assert api._find_image(nested, cainiao=True) == "https://cbu01.alicdn.com/img/sample.jpg"
    assert api._find_image(nested) == ""
    for prefix in ("https:", ""):
        picture["itemPic"] = prefix + "//example.org/image.jpg"
        assert api._find_image(nested, cainiao=True) == "https://example.org/image.jpg"


@pytest.mark.parametrize(
    "value",
    [None, "", "null", "i3/../x.jpg", "/file.png", "i3/123/s.jpg?redirect=1",
     "http://alicdn.com.example.org/x.jpg", "http://unrelated.example/x.jpg",
     "javascript:alert(1)", "data:image/png;base64,abc"],
)
def test_missing_and_unrelated_paths_are_not_promoted(api, value):
    assert not api._find_image({"itemPic": value, "logo": "logo.jpg"}, cainiao=True)
    assert not api._find_image({"imageUrl": "avatar.jpg"}, cainiao=True)
