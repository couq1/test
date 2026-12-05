"""Run evidence: runtime and Git state and an archive of the package code, for reproducible runs."""

import ast
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

from absg_data.storage.files import resource_reference, sha256


def package_root() -> Path:
    """Locate installed package code independently of the calling subpackage."""
    return Path(__file__).resolve().parents[1]


RUN_DOCUMENT_VERSION = "1.0.0"


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def log_event(event: str, **values: Any) -> None:
    print(json.dumps({"time": utc_now(), "event": event, **values}), flush=True)


def module_closure(module: str, *, root: Path | None = None) -> dict[str, str]:
    """Hash static package imports without importing or executing the inspected modules."""
    package = root if root is not None else package_root()
    pending = [module]
    visited: set[str] = set()
    paths: set[Path] = set()

    def locate(name: str) -> Path | None:
        parts = name.split(".")
        if parts[0] != "absg_data" or any(not p.isidentifier() for p in parts):
            return None
        path = package.joinpath(*parts[1:])
        if path.with_suffix(".py").is_file():
            return path.with_suffix(".py")
        if (path / "__init__.py").is_file():
            return path / "__init__.py"
        return None

    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        path = locate(name)
        if path is None:
            raise ValueError("batch_import_not_found")
        paths.add(path)
        parts = name.split(".")
        pending.extend(".".join(parts[:i]) for i in range(1, len(parts)))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                pending.extend(
                    a.name
                    for a in node.names
                    if a.name == "absg_data" or a.name.startswith("absg_data.")
                )
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parent = parts if path.name == "__init__.py" else parts[:-1]
                    base = ".".join(
                        parent[: len(parent) - node.level + 1] + (base.split(".") if base else [])
                    )
                if base == "absg_data" or base.startswith("absg_data."):
                    pending.append(base)
                    pending.extend(
                        base + "." + a.name
                        for a in node.names
                        if a.name != "*" and locate(base + "." + a.name) is not None
                    )
    return {p.relative_to(package).as_posix(): sha256(p) for p in sorted(paths)}


def runtime_fingerprint(project: Path) -> dict:
    """Execution versions are part of checkpoint compatibility, not merely log metadata."""
    lock = project / "uv.lock"
    return {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "packages": {
            name: version(name) for name in ("duckdb", "numpy", "PyYAML", "jsonschema", "pytz")
        },
        "lock_sha256": sha256(lock) if lock.is_file() else None,
    }


def archive_code(root: Path, run_folder: Path, *, name: str = "code") -> list[dict]:
    """Copy every module of this package into the run, so any job can be re-executed."""
    destination = run_folder / name
    destination.mkdir(parents=True, exist_ok=False)
    references = []
    package = package_root()
    for module in sorted(package.rglob("*.py")):
        archived = destination / module.relative_to(package)
        archived.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(module, archived)
        references.append(resource_reference(root, archived))
    return references


def completion_code(root: Path, run_folder: Path, original: list[dict]) -> list[dict] | None:
    """Keep the first-attempt archive and separately pin changed completion code."""
    archived = {
        (root / r["path"]).relative_to(run_folder / "code").as_posix(): r["sha256"]
        for r in original
    }
    current = {
        p.relative_to(package_root()).as_posix(): sha256(p)
        for p in sorted(package_root().rglob("*.py"))
    }
    if current == archived:
        return None
    # A retry may have archived completion code before its manifest write failed.
    final = run_folder / "code-final"
    if final.exists():
        actual = {p.relative_to(final).as_posix(): sha256(p) for p in final.rglob("*.py")}
        if actual == current:
            return [resource_reference(root, p) for p in sorted(final.rglob("*.py"))]
        # Preserve earlier evidence if completion itself is retried with different code.
        digest = hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest()[:16]
        name = "code-final/" + digest
        destination = run_folder / name
        if destination.exists():
            saved = {
                p.relative_to(destination).as_posix(): sha256(p) for p in destination.rglob("*.py")
            }
            if saved != current:
                raise ValueError("completion_archive_changed")
            return [resource_reference(root, p) for p in sorted(destination.rglob("*.py"))]
        return archive_code(root, run_folder, name=name)
    return archive_code(root, run_folder, name="code-final")


def _git(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, text=True, check=False
    )


def document_commit_status(root: Path, relative_path: str) -> dict:
    """Measure whether a document is tracked and identical to HEAD (workflow locks by commit)."""
    path = root / relative_path
    tracked = _git(root, "ls-files", "--error-unmatch", "--", relative_path).returncode == 0
    unchanged = (
        tracked and _git(root, "diff", "--quiet", "HEAD", "--", relative_path).returncode == 0
    )
    head = _git(root, "rev-parse", "HEAD")
    return {
        "path": relative_path,
        "sha256": sha256(path),
        "git_commit": head.stdout.strip() if head.returncode == 0 else None,
        "committed": unchanged,
    }
