"""Versioned storage references and project/input/output boundaries."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

STORAGE_DOCUMENT_VERSION = "2.0.0"


@dataclass(frozen=True)
class Layout:
    """Where each zone lives.

    `project` holds versioned specifications. `inputs` holds the restricted intake zones
    (landing, labels, cache) and `outputs` the published zones (development, holdout, runs).
    Both default to `<project>/data` and can be moved with ABSG_INPUT_ROOT / ABSG_OUTPUT_ROOT,
    so large outputs can live on another volume without changing any recorded reference:
    manifests store output paths relative to `outputs` and input paths relative to `inputs`.
    """

    project: Path
    inputs: Path
    outputs: Path

    @classmethod
    def resolve(cls, project: Path) -> Layout:
        project = project.resolve()
        default = project / "data"
        return cls(
            project=project,
            inputs=Path(os.environ.get("ABSG_INPUT_ROOT", default)).resolve(),
            outputs=Path(os.environ.get("ABSG_OUTPUT_ROOT", default)).resolve(),
        )

    def output_path(self, relative: str) -> Path:
        path = (self.outputs / relative).resolve()
        if not path.is_relative_to(self.outputs):
            raise ValueError("artifact_outside_output_root")
        return path

    def output_reference(self, document: dict, relative: str) -> Path:
        """Resolve the reference convention of the document, never by file existence."""
        version = document.get("schema_version")
        if version == STORAGE_DOCUMENT_VERSION:
            return self.output_path(relative)
        if version == "1.0.0":
            path = (self.project / relative).resolve()
            if not path.is_relative_to(self.outputs):
                raise ValueError("legacy_reference_outside_output_root")
            return path
        raise ValueError("unsupported_storage_document_version")

    def relative_output(self, path: Path) -> str:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.outputs):
            raise ValueError("artifact_outside_output_root")
        return resolved.relative_to(self.outputs).as_posix()
