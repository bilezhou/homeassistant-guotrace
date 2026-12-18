"""Create a deterministic manual install archive from an explicit allowlist."""

import json
import re
import tomllib
from argparse import ArgumentParser
from datetime import date
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = Path("custom_components/guotrace")
MODULES = (
    "__init__",
    "api",
    "changes",
    "config_flow",
    "const",
    "coordinator",
    "courier",
    "diagnostics",
    "entity",
    "follows",
    "frontend",
    "browser",
    "jd_render",
    "login_history",
    "pdd_render",
    "models",
    "notes",
    "organizer",
    "providers",
    "qr_login",
    "sensor",
    "supplement",
    "visibility",
    "web_login",
    "websocket",
    "xiaomi_qr",
)
FILES = (
    *(f"{name}.py" for name in MODULES),
    "manifest.json",
    "strings.json",
    "translations/en.json",
    "translations/zh-Hans.json",
    "brand/icon.png",
    "brand/icon@2x.png",
    "frontend/guotrace-card.js",
    "frontend/guotrace-map.js",
    "frontend/guotrace-atlas.json",
    "frontend/atlas-license.txt",
    "frontend/guotrace-logo.png",
)
CONTENTS = (
    *(COMPONENT / name for name in FILES),
    Path("LICENSE"),
    Path("NOTICE.md"),
    Path("blueprints/automation/guotrace/pickup_reminder.yaml"),
    Path("blueprints/automation/guotrace/parcel_updates.yaml"),
)


def validate_changelog(content: str, version: str) -> None:
    """Require a dated, nonempty entry for the version being packaged."""
    expected = f"## {version} "
    sections = re.split(r"(?=^## )", content, flags=re.MULTILINE)[1:]
    matches = [section for section in sections if section.startswith(expected)]
    if len(matches) != 1 or matches[0] != sections[0]:
        raise ValueError(f"CHANGELOG.md must start with a single entry for {version}")
    heading, _, notes = matches[0].partition("\n")
    day = re.match(r"· (\d{4}-\d{2}-\d{2})(?:\s|$)", heading.removeprefix(expected))
    if not day or not re.search(r"^[-*][ \t]+\S", notes, re.MULTILINE):
        raise ValueError(f"CHANGELOG.md needs a date and release notes for {version}")
    date.fromisoformat(day[1])


def release_version() -> str:
    """Refuse a mixed frontend/backend build."""

    def read(name: Path) -> str:
        return (ROOT / name).read_text(encoding="utf-8")

    version = json.loads(read(COMPONENT / "manifest.json"))["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Expected a stable X.Y.Z version")
    if tomllib.loads(read(Path("pyproject.toml")))["project"]["version"] != version:
        raise ValueError("Project version mismatch")
    validate_changelog(read(Path("CHANGELOG.md")), version)
    for path, fragment in (
        (COMPONENT / "const.py", f'VERSION = "{version}"'),
        (COMPONENT / "frontend/guotrace-card.js", f'const CARD_VERSION = "{version}"'),
        (Path("README.md"), f"guotrace-card.js?v={version}"),
        (Path("docs/dashboard.md"), f"guotrace-card.js?v={version}"),
    ):
        if fragment not in read(path):
            raise ValueError(f"Version mismatch in {path}")
    return version


def build(output: Path) -> Path:
    """Exclude local configuration, personal data, caches and unrelated files."""
    version = release_version()
    output.mkdir(exist_ok=True, parents=True)
    target = output / f"GuoTrace-HomeAssistant-v{version}.zip"
    # Stored entries avoid zlib-version differences across operating systems.
    with ZipFile(target, "w", compression=ZIP_STORED) as archive:
        for name in sorted(CONTENTS, key=Path.as_posix):
            source = ROOT / name
            if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
                raise ValueError(f"Unsafe archive member: {name}")
            data = source.read_bytes()
            if name.suffix != ".png":
                data = data.replace(b"\r\n", b"\n")
            info = ZipInfo(name.as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    with ZipFile(target) as archive:
        if bad := archive.testzip():
            raise ValueError(f"CRC failure in {bad}")
    checksum = sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(
        f"{checksum}  {target.name}\n", encoding="ascii", newline="\n"
    )
    return target


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    print(build(parser.parse_args().output_dir))
