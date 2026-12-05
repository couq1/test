"""Specification checks for tests, not an adapter or a production validator."""

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
CHECKER = FormatChecker()
# Entity type and normalization are intrinsic to these parsers.
FIXED_HMAC_RULES = {
    "hostname_hmac": ("web_domain", "hostname_idna_lowercase"),
    "email_address_hmac": ("email_address", "email_domain_lowercase"),
    "email_recipients_hmac": ("email_address", "email_domain_lowercase"),
}


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def properties(contract, object_name):
    return next(obj for obj in contract["schema"] if obj["name"] == object_name)["properties"]


@CHECKER.checks("utc-timestamp", raises=(ValueError, TypeError))
def is_utc(value):
    parsed = datetime.fromisoformat(value)
    return "T" in value and parsed.tzinfo is not None and parsed.utcoffset() == timedelta(0)


def property_schema(prop):
    kind = prop["logicalType"]
    result = {"type": "string" if kind == "timestamp" else kind}
    if kind == "timestamp":
        result["format"] = "utc-timestamp"
    if "enum" in prop:
        result["enum"] = [item["value"] for item in prop["enum"]]
    if kind == "array":
        result["items"] = property_schema(prop["items"])
    for option in (
        "minimum",
        "maximum",
        "pattern",
        "minLength",
        "maxLength",
        "uniqueItems",
        "minItems",
        "maxItems",
    ):
        if option in prop.get("logicalTypeOptions", {}):
            result[option] = prop["logicalTypeOptions"][option]
    if not prop.get("required", False):
        return {"anyOf": [result, {"type": "null"}]}
    return result


def validate_record(contract, object_name, row):
    props = properties(contract, object_name)
    schema = {
        "type": "object",
        "properties": {p["name"]: property_schema(p) for p in props},
        "required": [p["name"] for p in props if p.get("required")],
        "additionalProperties": False,
    }
    Draft202012Validator(schema, format_checker=CHECKER).validate(row)


def sql_type(prop):
    kind = prop["logicalType"]
    if kind == "array":
        return sql_type(prop["items"]) + "[]"
    return {
        "string": "VARCHAR",
        "integer": "BIGINT",
        "number": "DOUBLE",
        "boolean": "BOOLEAN",
        "timestamp": "TIMESTAMPTZ",
    }[kind]


def quality_failures(contract, rows_by_object):
    """Execute contract SQL on typed DuckDB fixtures, including native LISTs."""
    dialect = {item["property"]: item["value"] for item in contract["customProperties"]}
    assert dialect["qualitySqlDialect"] == "duckdb"
    failures = set()
    with duckdb.connect(":memory:") as conn:
        conn.execute("SET TimeZone = 'UTC'")
        for obj in contract["schema"]:
            name = obj["name"]
            names = [p["name"] for p in obj["properties"]]
            columns = [f'"{p["name"]}" {sql_type(p)}' for p in obj["properties"]]
            conn.execute(f'CREATE TABLE "{name}" ({", ".join(columns)})')
            for row in rows_by_object.get(name, []):
                validate_record(contract, name, row)
                values = [row.get(n) for n in names]
                conn.execute(
                    f'INSERT INTO "{name}" VALUES ({", ".join("?" for _ in names)})', values
                )
        for obj in contract["schema"]:
            name = obj["name"]
            for rule in obj.get("quality", []):
                if rule["type"] == "sql":
                    count = conn.execute(rule["query"].replace("{object}", f'"{name}"')).fetchone()[
                        0
                    ]
                else:
                    assert rule["metric"] == "duplicateValues"
                    keys = rule["arguments"]["properties"]
                    values = [
                        tuple(row.get(k) for k in keys) for row in rows_by_object.get(name, [])
                    ]
                    count = sum(n - 1 for n in Counter(values).values() if n > 1)
                if count != rule["mustBe"]:
                    failures.add(rule["id"])
    return failures


def validate_mapping(mapping, sources, registry=None):
    """Check declaration relationships; do not execute any transform."""
    schema = json.loads((CONTRACTS / "mapping.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(mapping)
    policy = read(CONTRACTS / "privacy_policy.yaml")
    registry = registry or read(ROOT / "contracts/label_registry.yaml")
    assert mapping["privacy_policy_version"] == policy["policy_version"]
    source = mapping["source"]
    assert source["source_id"] in sources, "Mapping source_id must be registered in data/sources/"
    manifest = sources[source["source_id"]]
    assert source.get("release") == manifest.get("release")
    target = read(ROOT / mapping["target"]["contract"])
    assert mapping["target"]["version"] == target["version"]
    props = {p["name"]: p for p in properties(target, mapping["target"]["object"])}
    used = [name for rule in mapping["rules"] for name in rule["inputs"]]
    assert Counter(used) == Counter(source["columns"]), "Every source field needs exactly one rule"
    rules_by_input = {name: rule for rule in mapping["rules"] for name in rule["inputs"]}
    output_names = [name for rule in mapping["rules"] for name in rule["outputs"]]
    assert len(output_names) == len(set(output_names)), (
        "Multiple rules cannot silently overwrite output"
    )
    assert not set(output_names) & set(mapping["constants"])
    managed = {
        "source",
        "source_release",
        "schema_version",
        "mapping_version",
        "data_origin",
        "event_id",
        "raw_ref",
        "event_time",
        "event_time_status",
        "event_time_method",
        "observed_at",
        "observed_at_status",
        "observed_at_method",
        "available_at",
        "availability_status",
        "availability_method",
        "account_key_missing_reason",
    }
    assert not managed & (set(output_names) | set(mapping["constants"]))
    required = {name for name, prop in props.items() if prop.get("required")}
    assert required <= managed | set(output_names) | set(mapping["constants"]), (
        "Missing required event output"
    )
    if "data_origin" in props:
        Draft202012Validator(property_schema(props["data_origin"])).validate(
            manifest["provenance"]["data_origin"]
        )
    secret_inputs = {
        name
        for name in rules_by_input
        if any(
            re.search(pattern, name, re.IGNORECASE)
            for pattern in policy["secret_detection"]["field_name_patterns"]
        )
    }
    assert all(rules_by_input[name]["action"] == "drop" for name in secret_inputs), (
        "Secret-like source field must be dropped"
    )
    for name, value in mapping["constants"].items():
        assert props[name].get("classification") != "restricted", (
            "Protected identifiers must come from HMAC rules, not constants"
        )
        Draft202012Validator(property_schema(props[name]), format_checker=CHECKER).validate(value)
    identity_rules = []
    for rule in mapping["rules"]:
        key_types = set()
        assert rule["action"] in policy["field_categories"][rule["category"]]["allowed_actions"]
        transform = rule.get("transform")
        options = rule.get("options", {})
        for name in rule["outputs"]:
            assert name in props
            if props[name].get("classification") == "restricted":
                assert transform and "hmac" in transform, "Protected identity cannot be copied raw"
                expected = {
                    x["property"]: x["value"] for x in props[name].get("customProperties", [])
                }.get("identifierType")
                assert expected in policy["pseudonymization"]["identifier_types"]
                key_types.add(expected)
        if rule["action"] == "pseudonymize":
            assert transform and "hmac" in transform
        if transform and "hmac" in transform:
            assert len(key_types) == 1, "HMAC outputs must identify one entity type"
            identifier_type = next(iter(key_types))
            if transform in FIXED_HMAC_RULES:
                expected_type, normalization = FIXED_HMAC_RULES[transform]
                assert identifier_type == expected_type, "Parser and target entity type disagree"
            else:
                normalization = options["normalization"]
            identity_rules.append((identifier_type, normalization))
            for name in rule["outputs"]:
                if transform == "email_recipients_hmac" and name == "recipient_count":
                    assert props[name]["logicalType"] == "integer"
                    continue
                expected_kind = "array" if transform == "email_recipients_hmac" else "string"
                assert props[name]["logicalType"] == expected_kind, "HMAC output has the wrong type"
                assert props[name].get("classification") == "restricted"
        if transform == "copy":
            assert (
                len(rule["outputs"]) == 1 and props[rule["outputs"][0]]["logicalType"] == "string"
            )
        if transform in {"nonnegative_integer", "nonnegative_number"}:
            assert len(rule["outputs"]) == 1
            kinds = {"integer"} if transform == "nonnegative_integer" else {"number"}
            assert props[rule["outputs"][0]]["logicalType"] in kinds
        if transform == "enum_lookup":
            for case in options["cases"].values():
                assert set(case) == set(rule["outputs"])
                for name, value in case.items():
                    Draft202012Validator(property_schema(props[name])).validate(value)
        if rule.get("on_missing") == "unknown":
            assert rule["outputs"] == ["outcome"]
        if rule.get("on_missing") == "empty_set":
            assert transform == "email_recipients_hmac"
        if rule.get("on_missing") == "null":
            assert all(not props[name].get("required") for name in rule["outputs"])
    identity = mapping["identity"]
    if identity["strategy"] == "source_key":
        for name in identity["key_fields"] + identity["scope_fields"]:
            assert rules_by_input[name]["category"] == "provenance", (
                "Do not hash PII as a public record key"
            )
            assert name not in secret_inputs, "Secret fields cannot become event identity"
    for timing in mapping["time"].values():
        if timing["input"] is not None:
            assert timing["input"] in source["columns"]
            assert timing["input"] not in secret_inputs, "Secret fields cannot become time metadata"
            assert rules_by_input[timing["input"]]["category"] == "behavior_context", (
                "Time metadata must come from a classified behavior timestamp"
            )
        if timing["status"] != "unknown" and timing["timezone"] not in {"UTC", "source_offset"}:
            ZoneInfo(timing["timezone"])
    labels = mapping["labels"]
    if labels:
        binding = labels["target"]
        label_contract = read(ROOT / binding["contract"])
        assert binding["version"] == label_contract["version"]
        properties(label_contract, binding["object"])
    label_inputs = {i for r in mapping["rules"] if r["category"] == "label" for i in r["inputs"]}
    inline = labels.get("inline_fields", []) if labels else []
    assert label_inputs == {r["input"] for r in inline}, "Inline labels must be routed explicitly"
    assert all(rules_by_input[name]["action"] == "drop" for name in label_inputs)
    definitions = {
        r["label_id"]: r for r in registry["sources"].get(source["source_id"], {}).get("labels", [])
    }
    for definition in definitions.values():
        name = definition.get("source_field")
        if name in rules_by_input:
            assert (
                rules_by_input[name]["category"] == "label"
                and rules_by_input[name]["action"] == "drop"
            )
    inline_ids = [binding["label_id"] for binding in inline]
    assert len(inline_ids) == len(set(inline_ids)), "Duplicate inline label_id"
    for binding in inline:
        assert binding["label_id"] in definitions, "Unknown inline label_id for this source"
        definition = definitions[binding["label_id"]]
        assert binding["input"] == definition.get("source_field"), (
            "Inline label uses the wrong source field"
        )
        assert definition["target_type"] == "event"
        assert set(binding["values"].values()) <= set(definition["values"])
        assert not set(binding["values"]) & set(source["null_values"])
    assignments = [mapping["constants"]]
    assignments.extend(
        case
        for rule in mapping["rules"]
        if rule.get("transform") == "enum_lookup"
        for case in rule["options"]["cases"].values()
    )
    action_classes = next(
        item["value"]
        for item in target["customProperties"]
        if item["property"] == "eventClassByAction"
    )
    for assignment in assignments:
        action = assignment.get("action_type", mapping["constants"].get("action_type"))
        event_class = assignment.get("event_class", mapping["constants"].get("event_class"))
        if action is not None and event_class is not None:
            assert action_classes[action] == event_class
    return identity_rules


def validate_mapping_set(mappings, sources):
    """One run must not mix rules that produce incompatible keys in one namespace."""
    mapping_ids = set()
    normalizations = {}
    for mapping in mappings:
        identity_rules = validate_mapping(mapping, sources)
        assert mapping["mapping_id"] not in mapping_ids
        mapping_ids.add(mapping["mapping_id"])
        for identifier_type, normalization in identity_rules:
            key = (mapping["source"]["identity_namespace"], identifier_type)
            assert key not in normalizations or normalizations[key] == normalization, (
                "One identity namespace/type cannot use conflicting normalization rules"
            )
            normalizations[key] = normalization


def validate_annotation_links(rows, links, registry, known_targets, sources):
    contract = read(CONTRACTS / "dataset_labels.odcs.yaml")
    assert not quality_failures(contract, {"dataset_labels": rows, "dataset_label_links": links})
    for link in links:
        assert (link["target_source"], link["target_type"], link["target_key"]) in known_targets
    for row in rows:
        assert row["source"] in sources and row["source"] in registry["sources"], (
            "Unknown label source"
        )
        assert row.get("source_release") == sources[row["source"]].get("release"), (
            "Wrong label release"
        )
        definitions = {d["label_id"]: d for d in registry["sources"][row["source"]]["labels"]}
        assert row["label_id"] in definitions, "Unknown label_id for this source"
        definition = definitions[row["label_id"]]
        assert row["label_value"] in definition["values"]
        allowed_statuses = definition["values"][row["label_value"]]["verification_statuses"]
        assert row["verification_status"] in allowed_statuses, (
            "Verification status contradicts source evidence"
        )
        if "category_values" in definition:
            assert row.get("source_category") in definition["category_values"]
        else:
            assert row.get("source_category") is None
        related = [
            link
            for link in links
            if (link["source"], link["label_record_id"]) == (row["source"], row["label_record_id"])
        ]
        assert (row["target_source"], row["target_type"], row["target_key"]) in known_targets
        assert row["target_type"] == definition["target_type"]
        contexts = Counter(link["target_type"] for link in related)
        assert contexts == Counter(definition["required_contexts"]), "Wrong context types or counts"
        if definition.get("available_at") == "unknown":
            assert row.get("label_available_at") is None and row["availability_status"] == "unknown"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Validate mapping declarations; no data is processed"
    )
    parser.add_argument("paths", nargs="+", help="Paths relative to the team2 directory")
    args = parser.parse_args()
    manifests = {path.stem: read(path) for path in (ROOT / "data/sources").glob("*.yaml")}
    selected = []
    for name in args.paths:
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT):
            parser.error("Mapping path must be inside the team2 directory")
        selected.append((path, read(path)))
    validate_mapping_set([mapping for _, mapping in selected], manifests)
    for path, _ in selected:
        print(f"PASS {path.relative_to(ROOT)}")
