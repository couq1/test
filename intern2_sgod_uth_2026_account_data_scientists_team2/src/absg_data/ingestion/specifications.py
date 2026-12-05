"""Validated source requirements for event normalization."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from absg_data.ingestion.mapping import load_source as load_source_documents


@dataclass(frozen=True)
class SourceSpec:
    mapping: dict
    source_manifest: dict
    event_contract: dict
    policy: dict

    @property
    def source_id(self) -> str:
        return str(self.mapping["source"]["source_id"])

    @property
    def resource(self) -> str:
        return str(self.mapping["source"]["resource"])


def load_source_spec(root: Path, mapping_path: Path) -> SourceSpec:
    mapping, manifest, contract, policy = load_source_documents(root, mapping_path)
    return SourceSpec(mapping, manifest, contract, policy)
