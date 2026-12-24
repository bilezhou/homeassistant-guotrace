"""Validate local documentation links, feedback templates and the manual archive."""

import re
from hashlib import sha256
from urllib.parse import parse_qs, unquote, urlsplit
from zipfile import ZipFile

import pytest
import yaml

from scripts.build_release import COMPONENT, ROOT, build, validate_changelog


def test_docs_and_local_links():
    paths = [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]
    paths.extend(ROOT / folder / "README.md" for folder in ("assets", "blueprints", "custom_components"))
    for document in paths:
        content = document.read_text(encoding="utf-8")
        assert content.count("```") % 2 == 0, document
        links = re.findall(r'(?:\]\(|(?:src|href)=")([^)"]+)', content)
        for value in links:
            url = urlsplit(value)
            if url.scheme:
                continue
            path = (document.parent / unquote(url.path)).resolve() if url.path else document
            assert path.is_relative_to(ROOT) and path.is_file(), (document, value)
            if url.fragment:
                titles = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
                assert unquote(url.fragment) in titles, (document, value)
    for path in (ROOT / "docs/automation.md", ROOT / "README.md"):
        assert "blueprint_url=https%3A" in path.read_text(encoding="utf-8")


def test_guide_import_buttons_match_shipped_blueprints():
    for document in (ROOT / "README.md", ROOT / "docs/automation.md", ROOT / "blueprints/README.md"):
        page = document.read_text(encoding="utf-8")
        urls = re.findall(r'https://my\.home-assistant\.io/redirect/blueprint_import/\?[^)"\s]+', page)
        targets = {parse_qs(urlsplit(url).query)["blueprint_url"][0] for url in urls}
        for name in ("parcel_updates", "pickup_reminder"):
            source = ROOT / f"blueprints/automation/guotrace/{name}.yaml"
            url = f"https://github.com/bilezhou/homeassistant-guotrace/blob/main/{source.relative_to(ROOT).as_posix()}"
            assert source.is_file() and url in targets
            assert f"source_url: {url}" in source.read_text(encoding="utf-8")


def test_changelog_entries_are_unique_and_newest_first():
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = re.findall(r"^## (\d+\.\d+\.\d+) ", log, re.M)
    numbers = [tuple(map(int, version.split("."))) for version in versions]
    assert numbers and numbers == sorted(set(numbers), reverse=True)
    for version in versions:
        validate_changelog(log[log.index(f"## {version} "):], version)


@pytest.mark.parametrize("content", [
    "## 1.0.1 · 2026-12-13\n- Another version",
    "## 1.0.0 · 2026-12-13\n\n## 0.9.0 · 2026-12-12\n- Old notes",
    "## 1.0.0 · 2026-12-13\n- One\n## 1.0.0 · 2026-12-13\n- Two",
    "## 1.0.0 · 2026-02-30\n- Invalid date",
])
def test_reject_incomplete_changelog(content):
    with pytest.raises(ValueError):
        validate_changelog(content, "1.0.0")


def test_archived_issue_picker_routes_docker_to_maintained_repository():
    directory = ROOT / ".github/ISSUE_TEMPLATE"
    config = yaml.safe_load((directory / "config.yml").read_text(encoding="utf-8"))
    assert config["blank_issues_enabled"] is False
    assert {p.name for p in directory.iterdir()} == {"config.yml"}
    links = config["contact_links"]
    assert all(link["name"] and link["about"] for link in links)
    assert links[0]["url"] == "https://github.com/bilezhou/guotrace-docker/issues/new/choose"
    assert any(link["url"].endswith("/guotrace-docker/blob/main/UPDATING.md") for link in links)


def test_release_contents_and_reproducibility(tmp_path):
    first = build(tmp_path / "one")
    other = build(tmp_path / "two")
    assert first.read_bytes() == other.read_bytes()
    sha = sha256(first.read_bytes()).hexdigest()
    assert first.with_suffix(".zip.sha256").read_text(encoding="ascii").split() == [sha, first.name]
    expected = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / COMPONENT).rglob("*")
        if path.is_file() and (path.suffix in {".py", ".js", ".json", ".png"} or path.name == "atlas-license.txt")
    }
    with ZipFile(first) as archive:
        assert set(archive.namelist()) == expected | {
            "LICENSE",
            "NOTICE.md",
            "blueprints/automation/guotrace/pickup_reminder.yaml",
            "blueprints/automation/guotrace/parcel_updates.yaml",
        }
        assert "custom_components/guotrace/manifest.json" in archive.namelist()
        assert archive.testzip() is None
