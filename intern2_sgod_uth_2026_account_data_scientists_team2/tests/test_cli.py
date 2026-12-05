"""CLI discovery must work without importing notebook-only dependencies or reading data."""

import os
import subprocess
import sys

import pytest
from absg_data.storage.provenance import package_root


@pytest.mark.parametrize(
    "module,option",
    [
        ("absg_data", "--mapping"),
        ("absg_data.research", "--curated-run"),
        ("absg_data.research.features", "--dictionary"),
        ("absg_data.eda", "--timeout"),
    ],
)
def test_module_entry_points_outside_project(tmp_path, module, option):
    result = subprocess.run(
        [sys.executable, "-m", module, "--help"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(package_root().parent)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert option in result.stdout
    assert "RuntimeWarning" not in result.stderr
