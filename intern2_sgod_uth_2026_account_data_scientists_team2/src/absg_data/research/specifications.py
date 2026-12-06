"""Annotation semantics and registered split requirements for research."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from absg_data.infrastructure.configuration import read_yaml
from absg_data.ingestion.mapping import load_declaration, manifest_resource
from absg_data.ingestion.specifications import SourceSpec
from absg_data.research.splitting import load_split

SPLIT_RULES = "research/holdout_rules.md"


@dataclass(frozen=True)
class ResearchSpec(SourceSpec):
    """Research adds annotation semantics and a registered split to source normalization."""

    label_contract: dict
    registry: dict
    split_config: dict

    def label_definitions(self) -> dict[str, dict]:
        source = self.registry["sources"].get(self.source_id, {})
        return {d["label_id"]: d for d in source.get("labels", [])}

    def inline_labels(self) -> list[dict]:
        return list((self.mapping.get("labels") or {}).get("inline_fields", []))

    def external_labels(self) -> list[dict]:
        """Labels read from their own resource and matched to events of this mapping."""
        return [
            d
            for d in self.label_definitions().values()
            if d.get("derivation", {}).get("label_resource")
            and d["derivation"].get("event_resource") == self.resource
        ]


def load_research_spec(root: Path, mapping_path: Path) -> ResearchSpec:
    mapping, source_manifest, event_contract, policy, registry = load_declaration(
        root, mapping_path
    )
    declaration = ResearchSpec(
        mapping=mapping,
        source_manifest=source_manifest,
        event_contract=event_contract,
        label_contract=read_yaml(root / "contracts/dataset_labels.odcs.yaml"),
        policy=policy,
        registry=registry,
        split_config=load_split(root / SPLIT_RULES, mapping["source"]["source_id"]),
    )
    _check_labels(declaration)
    _check_split(declaration)
    return declaration


def _check_labels(declaration: ResearchSpec) -> None:
    columns = set(declaration.mapping["source"]["columns"])
    for definition in declaration.external_labels():
        derivation = definition["derivation"]
        manifest_resource(declaration.source_manifest, derivation["label_resource"])
        if set(derivation["match"]) - set(derivation["columns"]):
            raise ValueError("external_label_match_column_unknown")
        if set(derivation["match"].values()) - columns:
            raise ValueError("external_label_event_column_unknown")
        if derivation["value"] not in definition["values"]:
            raise ValueError("external_label_value_unknown")
        if definition["target_type"] != "event":
            raise ValueError("external_label_target_unsupported")


def _check_split(declaration: ResearchSpec) -> None:
    config = declaration.split_config
    if config["resource"] not in (None, declaration.resource):
        raise ValueError("split_resource_mismatch")
    columns = set(declaration.mapping["source"]["columns"])
    if config["label"]["kind"] != "unit" and {config["time_field"], config["account_field"]} - columns:
        raise ValueError("split_column_unknown")
    if config["label"]["kind"] == "unit":
        if config["account_field"] not in columns:
            raise ValueError("split_column_unknown")
        label = config["label"]
        if {
            label["account_column"],
            label["release_column"],
            label["scenario_column"],
        } - set(label["columns"]):
            raise ValueError("split_column_unknown")
        manifest_resource(declaration.source_manifest, label["resource"])
        return
    label = config["label"]
    if label["kind"] == "inline":
        if label["field"] not in columns:
            raise ValueError("split_column_unknown")
        return
    external = {d["label_id"]: d for d in declaration.external_labels()}
    definition = external.get(label["label_id"])
    if definition is None or definition["derivation"]["label_resource"] != label["resource"]:
        raise ValueError("split_label_resource_mismatch")
    if {label["time_column"], label["account_column"]} - set(definition["derivation"]["columns"]):
        raise ValueError("split_column_unknown")
