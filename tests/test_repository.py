"""Repository-level checks that do not require Home Assistant."""

from __future__ import annotations

import json
from pathlib import Path
import struct
import tomllib


ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "guotrace"


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def test_manifest_is_a_config_flow_cloud_service() -> None:
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "guotrace"
    assert manifest["config_flow"] is True
    assert manifest["integration_type"] == "service"
    assert manifest["iot_class"] == "cloud_polling"
    assert manifest["version"]
    assert manifest["requirements"] == []


def test_taobao_renewal_and_distinct_errors_are_translated() -> None:
    for path in [COMPONENT / "strings.json", *(COMPONENT / "translations").glob("*.json")]:
        config = json.loads(path.read_text(encoding="utf-8"))["config"]
        assert config["step"]["taobao_qr"]["data"]["renew_qr"]
        assert "{qr_count}" in config["step"]["taobao_qr"]["description"]
        assert config["error"]["qr_repeated"]
        keys = ("qr_parcel_auth_failed", "qr_parcel_response_failed",
                "qr_parcel_token_failed", "qr_parcel_session_expired")
        assert len({config["error"][key] for key in keys}) == len(keys)


def test_hacs_metadata_matches_integration_layout() -> None:
    metadata = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert metadata["name"] == "裹迹 · GuoTrace"
    assert metadata["render_readme"] is True
    assert (COMPONENT / "manifest.json").is_file()


def test_release_versions_and_dashboard_defaults_are_consistent() -> None:
    version = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))["version"]
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == version
    assert f'VERSION = "{version}"' in (COMPONENT / "const.py").read_text(encoding="utf-8")
    js = (COMPONENT / "frontend/guotrace-card.js").read_text(encoding="utf-8")
    assert f'const CARD_VERSION = "{version}"' in js
    assert f"guotrace-card.js?v={version}" in (ROOT / "README.md").read_text(encoding="utf-8")
    dashboard = (COMPONENT / "frontend.py").read_text(encoding="utf-8")
    for key in ("completed_days", "max_items"):
        assert f'"{key}": 0' in dashboard
    for file in ("config_flow.py", "coordinator.py", "providers.py", "api.py"):
        assert "completed_days" not in (COMPONENT / file).read_text(encoding="utf-8").lower()


def test_brand_assets_have_home_assistant_dimensions() -> None:
    assert _png_size(COMPONENT / "brand" / "icon.png") == (256, 256)
    assert _png_size(COMPONENT / "brand" / "icon@2x.png") == (512, 512)
    assert _png_size(COMPONENT / "frontend" / "guotrace-logo.png") == (512, 512)


def test_frontend_bundle_registers_expected_card_and_websocket_command() -> None:
    source = (COMPONENT / "frontend" / "guotrace-card.js").read_text(encoding="utf-8")
    assert "guotrace-card" in source
    assert "guotrace/packages" in source
    assert "window.customCards" in source
    assert "customElements.define" in source


def test_frontend_is_card_width_responsive_and_customizable() -> None:
    source = (COMPONENT / "frontend" / "guotrace-card.js").read_text(encoding="utf-8")
    assert "ResizeObserver" in source
    assert "size-narrow" in source
    assert "repeat(auto-fit" in source
    for option in (
        "layout",
        "columns",
        "min_item_width",
        "max_item_width",
        "content_max_width",
        "image_position",
        "font_scale",
        "card_background",
        "show_platform",
        "show_pickup",
        "show_completed",
    ):
        assert f'name: "{option}"' in source


def test_taobao_qr_login_and_real_mtop_provider_are_wired() -> None:
    flow = (COMPONENT / "config_flow.py").read_text(encoding="utf-8")
    qr_login = (COMPONENT / "qr_login.py").read_text(encoding="utf-8")
    providers = (COMPONENT / "providers.py").read_text(encoding="utf-8")

    assert "QrCodeSelector" in flow
    assert "async_step_taobao_qr" in flow
    assert "loginLegacy/qrCode/generate.do" in qr_login
    assert "loginLegacy/qrCode/query.do" in qr_login
    assert "class TaobaoClient" in providers
    assert "await self._cainiao.async_validate()" in providers
    assert "return TaobaoClient(session, data)" in providers


def test_derivative_source_and_gpl_notice_are_prominent() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")

    for text in (readme, notice):
        assert "O96u/ParcelHelper" in text
        assert "二次开发" in text
        assert "GPL-3.0-only" in text
    assert "GNU GENERAL PUBLIC LICENSE" in license_text
    assert "Version 3, 29 June 2007" in license_text
