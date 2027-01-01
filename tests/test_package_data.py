"""Package-data entries name a discovered package and match files."""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]["package-data"]
# codex/ lies outside src/, so neither its code nor its templates are in the wheel.
NOT_PACKAGED = {"codex.contract_governance.templates"}


@pytest.mark.parametrize("package", sorted(set(ENTRIES) - NOT_PACKAGED))
def test_package_data_matches_files(package):
    # Packages are discovered under src/, so "src." must not be part of the name.
    folder = (ROOT / "src").joinpath(*package.split("."))
    for pattern in ENTRIES[package]:
        assert list(folder.glob(pattern)), f"{package}: {pattern} ships nothing"
