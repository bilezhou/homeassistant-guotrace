"""Helpers for testing pure GuoTrace modules without a Home Assistant install."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPONENT_ROOT = PROJECT_ROOT / "custom_components" / "guotrace"


def load_source_module(name: str, filename: str) -> ModuleType:
    """Load one source file directly, bypassing the integration package initializer."""

    spec = importlib.util.spec_from_file_location(name, COMPONENT_ROOT / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def models() -> ModuleType:
    return load_source_module("guotrace_test_models", "models.py")


@pytest.fixture
def qr_login(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    package = ModuleType("guotrace_test_package")
    package.__path__ = [str(COMPONENT_ROOT)]
    monkeypatch.setitem(sys.modules, package.__name__, package)
    return importlib.import_module(f"{package.__name__}.qr_login")
