"""Compile the supported declarative transforms into bounded-memory DuckDB work."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import re
from pathlib import Path

from duckdb import DuckDBPyConnection
from duckdb.func import FunctionNullHandling
from jsonschema import Draft202012Validator

from absg_data.infrastructure.configuration import read_yaml
from absg_data.infrastructure.database import ident, literal
from absg_data.ingestion.timestamps import compile_times, validate_time_rules
from absg_data.storage.files import compact

SQL_TYPES = {
    "string": "VARCHAR",
    "integer": "BIGINT",
    "number": "DOUBLE",
    "boolean": "BOOLEAN",
    "timestamp": "TIMESTAMPTZ",
    "array": "VARCHAR[]",
}


def key_from_environment(policy: dict) -> tuple[str, bytes]:
    spec = policy["pseudonymization"]["key"]
    version = os.environ.get(spec["version_env"], "")
    if not re.fullmatch(spec["version_pattern"], version):
        raise ValueError("key_unavailable")
    encoded = os.environ.get(spec["key_env_template"].format(version=version), "")
    try:
        key = bytes.fromhex(encoded)
    except ValueError:
        raise ValueError("key_unavailable") from None
    if len(key) < spec["min_bytes"]:
        raise ValueError("key_unavailable")
    return version, key


def identifier_hash(
    namespace: str, kind: str, value: str, normalization: str, key: bytes
) -> str | None:
    if normalization == "ip_address":
        try:
            value = str(ipaddress.ip_address(value))
        except ValueError:
            return None
    elif normalization != "preserve_exact":
        raise ValueError("unsupported_identifier_normalization")
    return hmac.new(
        key, compact([namespace, kind, value]).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def manifest_resource(manifest: dict, name: str) -> dict:
    """The manifest entry of a named resource; names are the link between mapping and artifact."""
    names = [resource.get("resource") for resource in manifest.get("resources", [])]
    if None in names or len(set(names)) != len(names):
        raise ValueError("manifest_resource_names_invalid")
    for resource in manifest["resources"]:
        if resource["resource"] == name:
            return resource
    raise ValueError("mapping_resource_not_in_manifest")


def load_source(root: Path, mapping_path: Path) -> tuple[dict, dict, dict, dict]:
    mapping = read_yaml(mapping_path)
    schema = json.loads((root / "contracts/mapping.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(mapping)
    source_id = mapping["source"]["source_id"]
    manifest = read_yaml(root / f"data/sources/{source_id}.yaml")
    manifest_resource(manifest, mapping["source"]["resource"])
    policy = read_yaml(root / "contracts/privacy_policy.yaml")
    contract = read_yaml(root / mapping["target"]["contract"])
    if (
        mapping["target"]["version"] != contract["version"]
        or mapping["privacy_policy_version"] != policy["policy_version"]
    ):
        raise ValueError("specification_version_mismatch")
    columns = mapping["source"]["columns"]
    inputs = [name for rule in mapping["rules"] for name in rule["inputs"]]
    if sorted(inputs) != sorted(columns) or len(set(inputs)) != len(inputs):
        raise ValueError("unmapped_source_field")
    for rule in mapping["rules"]:
        if rule["action"] not in policy["field_categories"][rule["category"]]["allowed_actions"]:
            raise ValueError("action_not_allowed")
        for name in rule["inputs"]:
            if (
                any(
                    re.search(pattern, name, re.I)
                    for pattern in policy["secret_detection"]["field_name_patterns"]
                )
                and rule["action"] != "drop"
            ):
                raise ValueError("secret_field_not_dropped")
    if manifest.get("release") != mapping["source"].get("release"):
        raise ValueError("source_release_mismatch")
    validate_time_rules(mapping, policy)
    _validate_outputs(mapping, contract)
    if any(
        rule.get("transform") not in TRANSFORMS
        for rule in mapping["rules"]
        if rule["action"] != "drop"
    ):
        raise ValueError("unsupported_transform")
    return mapping, manifest, contract, policy


def _validate_outputs(mapping: dict, contract: dict) -> None:
    properties = {p["name"]: p for p in contract["schema"][0]["properties"]}
    automatic = {
        "source",
        "source_release",
        "event_id",
        "schema_version",
        "raw_ref",
        "mapping_version",
        "data_origin",
        "account_key_missing_reason",
        "event_time",
        "event_time_status",
        "event_time_method",
        "observed_at",
        "observed_at_status",
        "observed_at_method",
        "available_at",
        "availability_status",
        "availability_method",
    }
    protected = {
        name
        for name, prop in properties.items()
        if any(c["property"] == "identifierType" for c in prop.get("customProperties", []))
    }
    outputs = list(mapping["constants"])
    if set(outputs) & protected:
        raise ValueError("protected_identifier_constant")
    for rule in mapping["rules"]:
        outputs.extend(rule["outputs"])
        if set(rule["outputs"]) & protected and (
            rule.get("transform") != "identifier_hmac" or rule["action"] != "pseudonymize"
        ):
            raise ValueError("identifier_requires_hmac")
    if len(outputs) != len(set(outputs)):
        raise ValueError("duplicate_mapping_output")
    if set(outputs) - set(properties) or set(outputs) & automatic:
        raise ValueError("mapping_output_forbidden")
    if set(mapping["source"]["columns"]) & {"rn", "_artifact_sha", "_artifact_rn"}:
        raise ValueError("reserved_source_column")


def load_declaration(root: Path, mapping_path: Path) -> tuple[dict, dict, dict, dict, dict]:
    """Compatibility loader for research declarations."""
    mapping, manifest, contract, policy = load_source(root, mapping_path)
    return mapping, manifest, contract, policy, read_yaml(root / "contracts/label_registry.yaml")


Fragments = tuple[dict[str, str], list[tuple[str, str]]]


def _register_protected_identifier(
    connection: DuckDBPyConnection, namespace: str, key: bytes
) -> None:
    """Define `protected_identifier(kind, normalization, token)` as native HMAC-SHA-256.

    RFC 2104 with two native SHA-256 operations avoids a Python callback per row. The pads stay
    in process memory and are never interpolated into SQL or written as fields.
    """
    block_key = hashlib.sha256(key).digest() if len(key) > 64 else key
    block_key = block_key.ljust(64, b"\0")
    inner_pad = bytes(x ^ 0x36 for x in block_key)
    outer_pad = bytes(x ^ 0x5C for x in block_key)
    connection.create_function("private_inner_pad", lambda: inner_pad, [], "BLOB")
    connection.create_function("private_outer_pad", lambda: outer_pad, [], "BLOB")

    def canonical_ip(token: str | None) -> str | None:
        if token is None:
            return None
        try:
            return str(ipaddress.ip_address(token))
        except ValueError:
            return None

    connection.create_function(
        "canonical_ip",
        canonical_ip,
        ["VARCHAR"],
        "VARCHAR",
        null_handling=FunctionNullHandling.SPECIAL,
    )
    octet = "(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])"
    ipv4_pattern = octet + r"(\." + octet + "){3}"
    normalized = (
        f"CASE WHEN normalization='preserve_exact' THEN token WHEN "
        f"regexp_full_match(token,{literal(ipv4_pattern)}) THEN token ELSE "
        f"canonical_ip(token) END"
    )
    message = f"CAST(json_array({literal(namespace)},kind,({normalized})) AS VARCHAR)"
    connection.execute(
        f"CREATE TEMP MACRO protected_identifier(kind,normalization,token) "
        f"AS CASE WHEN token IS NULL OR ({normalized}) IS NULL THEN NULL "
        f"ELSE sha256(private_outer_pad() || "
        f"unhex(sha256(private_inner_pad() || encode({message})))) END"
    )


def _cleaned(name: str, null_tokens: list[str]) -> str:
    column = ident(name)
    if not null_tokens:
        return column
    tokens = ",".join(literal(x) for x in null_tokens)
    return f"CASE WHEN {column} IN ({tokens}) THEN NULL ELSE {column} END"


def _copy(rule: dict, raw: str, properties: dict) -> Fragments:
    return {rule["outputs"][0]: raw}, []


def _nonnegative(rule: dict, raw: str, properties: dict) -> Fragments:
    integer = rule["transform"] == "nonnegative_integer"
    parsed = f"try_cast({raw} AS {'BIGINT' if integer else 'DOUBLE'})"
    invalid = f"{parsed} IS NULL OR {parsed}<0 OR NOT isfinite({parsed})"
    if integer:
        invalid += f" OR NOT regexp_full_match({raw}, '[+]?[0-9]+')"
    return (
        {rule["outputs"][0]: parsed},
        [(f"({raw} IS NOT NULL AND ({invalid}))", "invalid_numeric")],
    )


def _enum_lookup(rule: dict, raw: str, properties: dict) -> Fragments:
    cases = rule["options"]["cases"]
    default = "'unknown'" if rule["on_missing"] == "unknown" else "NULL"
    produced = {
        output: "CASE "
        + " ".join(
            f"WHEN {raw}={literal(token)} THEN {literal(case[output])}"
            for token, case in cases.items()
        )
        + f" ELSE {default} END"
        for output in rule["outputs"]
    }
    known = ",".join(literal(x) for x in cases)
    return produced, [(f"({raw} IS NOT NULL AND {raw} NOT IN ({known}))", "invalid_enum")]


def _identifier_hmac(rule: dict, raw: str, properties: dict) -> Fragments:
    output = rule["outputs"][0]
    kind = next(
        x["value"]
        for x in properties[output]["customProperties"]
        if x["property"] == "identifierType"
    )
    expression = (
        f"CASE WHEN {raw} IS NULL THEN NULL ELSE "
        f"protected_identifier({literal(kind)},"
        f"{literal(rule['options']['normalization'])},{raw}) END"
    )
    return (
        {output: expression},
        [(f"({raw} IS NOT NULL AND {expression} IS NULL)", "invalid_identifier")],
    )


# Each declared transform compiles to SQL fragments; a transform absent here is unsupported.
TRANSFORMS = {
    "copy": _copy,
    "nonnegative_integer": _nonnegative,
    "nonnegative_number": _nonnegative,
    "enum_lookup": _enum_lookup,
    "identifier_hmac": _identifier_hmac,
}


def _rule_fragments(mapping: dict, properties: dict, *, validate_labels: bool = True) -> Fragments:
    values: dict[str, str] = {}
    errors: list[tuple[str, str]] = []
    null_tokens = mapping["source"]["null_values"]
    for rule in mapping["rules"]:
        if rule["action"] == "drop":
            continue
        if len(rule["inputs"]) != 1:
            raise ValueError("unsupported_transform_arity")
        compile_rule = TRANSFORMS.get(rule["transform"])
        if compile_rule is None:
            raise ValueError("unsupported_transform")
        raw = _cleaned(rule["inputs"][0], null_tokens)
        produced, rule_errors = compile_rule(rule, raw, properties)
        errors.extend(rule_errors)
        if rule["on_missing"] == "reject_record":
            errors.append((f"({raw} IS NULL)", "missing_required_input"))
        values.update(produced)
    for binding in (
        (mapping.get("labels") or {}).get("inline_fields", []) if validate_labels else []
    ):
        raw = ident(binding["input"])
        tokens = ",".join(literal(x) for x in binding["values"])
        errors.append((f"({raw} IS NULL OR {raw} NOT IN ({tokens}))", "invalid_label"))
    return values, errors


def _identity_fragments(
    mapping: dict, source_sha: str, *, artifact_context: bool = False
) -> tuple[str, list[tuple[str, str]]]:
    """Event identity of contracts/README 4.2, serialized as a compact JSON array."""
    source = mapping["source"]
    prefix = (
        f"{literal(source['source_id'])},{literal(source.get('release'))},"
        f"{literal(source['resource'])},{literal(source['identity_namespace'])}"
    )
    identity = mapping["identity"]
    if identity["strategy"] != "source_key":
        if artifact_context:
            return f"json_array({prefix},_artifact_sha,CAST(_artifact_rn AS BIGINT))", []
        return f"json_array({prefix},{literal(source_sha)},CAST(rn AS BIGINT))", []
    keys, scope = identity["key_fields"], identity["scope_fields"]
    errors = [
        (f"({_cleaned(name, source['null_values'])} IS NULL)", "missing_source_key")
        for name in keys + scope
    ]
    sql = (
        f"json_array({prefix},json_array({','.join(ident(x) for x in scope)}),"
        f"json_array({','.join(ident(x) for x in keys)}))"
    )
    return sql, errors


def compile_events(
    connection: DuckDBPyConnection,
    mapping: dict,
    manifest: dict,
    contract: dict,
    key: bytes,
    source_sha: str,
    *,
    validate_labels: bool = True,
    artifact_context: bool = False,
) -> tuple[str, str]:
    """Return SQL for event fields and a safe first-error code, never raw payload."""
    source = mapping["source"]
    properties = contract["schema"][0]["properties"]
    _register_protected_identifier(connection, source["identity_namespace"], key)
    values, errors = _rule_fragments(
        mapping, {p["name"]: p for p in properties}, validate_labels=validate_labels
    )
    identity_sql, identity_errors = _identity_fragments(
        mapping, source_sha, artifact_context=artifact_context
    )
    errors.extend(identity_errors)
    values.update(
        {
            "source": literal(source["source_id"]),
            "source_release": literal(source.get("release")),
            "event_id": f"left(sha256(CAST({identity_sql} AS VARCHAR)),32)",
            "schema_version": literal(contract["version"]),
            "raw_ref": f"{literal(source['resource'] + ':')} || CAST(rn AS VARCHAR)",
            "mapping_version": literal(mapping["mapping_version"]),
            "data_origin": literal(manifest["provenance"]["data_origin"]),
        }
    )
    for name, value in mapping["constants"].items():
        values[name] = (
            "NULL"
            if value is None
            else literal(value)
            if isinstance(value, str)
            else str(value).lower()
        )
    timing, time_errors = compile_times(connection, mapping)
    values.update(timing)
    errors.extend(time_errors)
    values["account_key_missing_reason"] = (
        f"CASE WHEN {values.get('account_key', 'NULL')} IS NULL THEN 'source_absent' ELSE NULL END"
    )
    expressions = [
        f"CAST({values.get(p['name'], 'NULL')} AS {SQL_TYPES[p['logicalType']]}) "
        f"AS {ident(p['name'])}"
        for p in properties
    ]
    error_sql = (
        "CASE "
        + " ".join(f"WHEN {condition} THEN {literal(code)}" for condition, code in errors)
        + " ELSE NULL END"
        if errors
        else "NULL"
    )
    return ",\n".join(expressions), error_sql
