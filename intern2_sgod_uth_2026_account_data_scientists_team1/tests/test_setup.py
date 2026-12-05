"""Kiểm tra metadata và môi trường package Team 1."""

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_python_version() -> None:
    assert (3, 12) <= sys.version_info < (3, 14)


def test_lockfile_exists() -> None:
    assert (ROOT / "uv.lock").is_file()


def test_project_metadata() -> None:
    document = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = document["project"]
    assert project["name"] == "absg-team1"
    assert project["requires-python"] == ">=3.12,<3.14"
    assert "account behavior anomaly detection" in project["description"].lower()
    assert document["tool"]["uv"]["package"] is False
    assert "build-system" not in document
