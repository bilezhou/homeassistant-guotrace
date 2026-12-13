"""Validate local documentation links, feedback templates and the manual archive."""

import re
from hashlib import sha256
from urllib.parse import parse_qs, unquote, urlsplit
from zipfile import ZipFile

import yaml

from scripts.build_release import COMPONENT, ROOT, build


def test_docs_and_local_links():
    paths = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", *ROOT.glob("docs/*.md")]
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
    for document in (ROOT / "README.md", ROOT / "docs/automation.md"):
        page = document.read_text(encoding="utf-8")
        urls = re.findall(r'https://my\.home-assistant\.io/redirect/blueprint_import/\?[^)"\s]+', page)
        targets = {parse_qs(urlsplit(url).query)["blueprint_url"][0] for url in urls}
        for name in ("parcel_updates", "pickup_reminder"):
            source = ROOT / f"blueprints/automation/guotrace/{name}.yaml"
            url = f"https://github.com/bilezhou/homeassistant-guotrace/blob/main/{source.relative_to(ROOT).as_posix()}"
            assert source.is_file() and url in targets
            assert f"source_url: {url}" in source.read_text(encoding="utf-8")


def test_issue_forms():
    directory = ROOT / ".github/ISSUE_TEMPLATE"
    for name in ("bug_report", "feature_request"):
        form = yaml.safe_load((directory / f"{name}.yml").read_text(encoding="utf-8"))
        fields = [item for item in form["body"] if item["type"] != "markdown"]
        assert form["name"] and form["description"]
        assert len({item["id"] for item in fields}) == len(fields)
        assert any(item.get("validations", {}).get("required") for item in fields)


def test_release_contents_and_reproducibility(tmp_path):
    first = build(tmp_path / "one")
    other = build(tmp_path / "two")
    assert first.read_bytes() == other.read_bytes()
    sha = sha256(first.read_bytes()).hexdigest()
    assert first.with_suffix(".zip.sha256").read_text(encoding="ascii").split() == [sha, first.name]
    expected = {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / COMPONENT).rglob("*")
        if path.is_file() and path.suffix in {".py", ".js", ".json", ".png"}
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
