"""Tests for declarations and contract invariants, without source datasets."""

import copy
import json
import re

import duckdb
import pytest
import yaml
from jsonschema import Draft202012Validator, ValidationError, validators

from tests.spec_support import (
    CONTRACTS,
    ROOT,
    properties,
    quality_failures,
    read,
    validate_annotation_links,
    validate_mapping,
    validate_mapping_set,
    validate_record,
)

EVENTS = read(CONTRACTS / "account_events.odcs.yaml")
LABELS = read(CONTRACTS / "dataset_labels.odcs.yaml")
# Synthetic identifiers in the contract format: 128-bit hex (contracts/README.md 4.2, 4.4).
E1 = "e1" + "0" * 30
L1 = "1" * 32
L2 = "2" * 32
ABSENT_LABEL = "f" * 32
POLICY = read(CONTRACTS / "privacy_policy.yaml")
REGISTRY = read(CONTRACTS / "label_registry.yaml")
EXAMPLE = ROOT / "tests/fixtures/mapping-v0.3.yaml"
SOURCES = {p.stem: read(p) for p in (ROOT / "data/sources").glob("*.yaml")}
SOURCES.update(
    {
        "fixture_auth": {
            "source_id": "fixture_auth",
            "provenance": {"data_origin": "lab_observed"},
        },
        "fixture_labels": {"source_id": "fixture_labels"},
    }
)


def event(**changes):
    value = {
        "source": "fixture_auth",
        "event_id": E1,
        "schema_version": "0.6.1",
        "mapping_version": "0.1.0",
        "raw_ref": "authentication:1",
        "data_origin": "lab_observed",
        "event_class": "authentication",
        "action_type": "login",
        "stage": "observed",
        "outcome": "unknown",
        "event_time_status": "unknown",
        "observed_at_status": "unknown",
        "availability_status": "unknown",
        "account_key": "a" * 64,
    }
    value.update(changes)
    return value


def annotation(source="fixture_labels", **changes):
    value = {
        "source": source,
        "label_record_id": L1,
        "schema_version": "0.2.0",
        "mapping_version": "0.1.0",
        "label_id": "fixture.review",
        "label_value": "reviewed",
        "verification_status": "independently_verified",
        "target_source": "fixture_auth",
        "target_type": "account",
        "target_key": "a" * 64,
        "evidence_ref": "opaque:evidence:1",
        "availability_status": "unknown",
    }
    value.update(changes)
    return value


def link(source="fixture_labels", **changes):
    value = {
        "source": source,
        "label_record_id": L1,
        "target_source": "fixture_auth",
        "target_type": "account",
        "target_key": "a" * 64,
    }
    value.update(changes)
    return value


def fixture_registry(target="account"):
    return {
        "sources": {
            "fixture_labels": {
                "labels": [
                    {
                        "label_id": "fixture.review",
                        "target_type": target,
                        "values": {
                            "reviewed": {
                                "meaning": "Reviewer marked it reviewed",
                                "verification_statuses": [
                                    "source_reported",
                                    "independently_verified",
                                ],
                            },
                            "unreviewed": {
                                "meaning": "No review verdict",
                                "verification_statuses": ["unverified"],
                            },
                        },
                        "absence_meaning": "No record means no review was reported",
                        "required_contexts": {},
                        "available_at": "unknown",
                    }
                ]
            }
        }
    }


@pytest.mark.parametrize("path", sorted(CONTRACTS.glob("*.odcs.yaml")), ids=lambda p: p.name)
def test_contracts_follow_official_odcs_schema(path):
    schema = json.loads((ROOT / "tests/vendor/odcs-v3.2.0.schema.json").read_text(encoding="utf-8"))
    cls = validators.validator_for(schema)
    cls.check_schema(schema)
    cls(schema).validate(read(path))


def test_mapping_schema_is_valid_and_example_is_consistent():
    schema = json.loads((CONTRACTS / "mapping.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validate_mapping(read(EXAMPLE), SOURCES)


def test_submitted_source_mapping_declarations():
    paths = sorted(ROOT.glob("mappings/*/*.yaml"))
    if not paths:
        pytest.skip("No source mapping submissions yet")
    sources = {p.stem: read(p) for p in (ROOT / "data/sources").glob("*.yaml")}
    validate_mapping_set([read(path) for path in paths], sources)


@pytest.mark.parametrize(
    "path", sorted((ROOT / "data/sources").glob("*.yaml")), ids=lambda p: p.stem
)
def test_source_manifest_and_datasheet_reference_each_other(path):
    manifest = read(path)
    assert manifest["source_id"] == path.stem
    datasheet = ROOT / manifest["assessment"]
    text = datasheet.read_text(encoding="utf-8")
    front = yaml.safe_load(text.split("---")[1])
    assert front["source_id"] == path.stem
    assert (datasheet.parent / front["source_manifest"]).resolve() == path.resolve()
    stated = re.search(r"`data_origin: ([a-z_]+)`", text)
    if stated:
        assert stated.group(1) == manifest["provenance"]["data_origin"]


def test_scenario_catalog_traces_to_the_event_contract():
    catalog = read(ROOT / "research/scenarios/catalog.yaml")
    assert catalog["contract_version"] == read(ROOT / catalog["contract"])["version"]
    props = {p["name"]: p for p in properties(EVENTS, "account_events")}

    def enum(field):
        return {item["value"] for item in props[field]["enum"]}

    signals = {s["id"]: s for s in catalog["signals"]}
    assert len(signals) == len(catalog["signals"])
    for signal in signals.values():
        assert signal["description"].strip()
        if signal["source"] == "context":
            assert not {"action_types", "fields", "values"} & set(signal)
            continue
        assert signal["source"] == "account_events"
        assert set(signal.get("action_types", [])) <= enum("action_type")
        assert set(signal["fields"]) <= set(props)
        for field, values in signal.get("values", {}).items():
            assert field in signal["fields"] and set(values) <= enum(field)

    def step_key(step):
        return step["action"], step.get("stage", "requested")

    scenarios = catalog["scenarios"]
    assert len({s["id"] for s in scenarios}) == len(scenarios)
    used = set()
    for scenario in scenarios:
        assert re.fullmatch(r"SC-[0-9]{2}", scenario["id"])
        assert scenario["threat_basis"] and all(ref.strip() for ref in scenario["threat_basis"])
        assert scenario["actor"] in {"T1", "T2", "T3"}
        assert scenario["evidence_status"] in {"hypothesized", "validated"}
        assert all(re.fullmatch(r"T[0-9]{4}(\.[0-9]{3})?", t) for t in scenario["attack"])
        for step in scenario["sequence"] + scenario["benign_counterpart"]["sequence"]:
            action, stage = step_key(step)
            assert action in enum("action_type") and stage in enum("stage")
        assert step_key(scenario["target_action"]) in map(step_key, scenario["sequence"]), (
            "Target action must be a step of the attack sequence"
        )
        assert set(scenario["required_signals"]) <= set(signals)
        used |= set(scenario["required_signals"])
    assert used == set(signals), "Every inventoried signal is required by a scenario"


def test_unlabeled_source_needs_no_dataset_release():
    mapping = read(EXAMPLE)
    mapping["source"].pop("schema_version")
    assert "release" not in mapping["source"] and mapping["labels"] is None
    validate_mapping(mapping, SOURCES)


def test_unknown_time_and_file_record_strategy_are_supported():
    mapping = read(EXAMPLE)
    mapping["time"]["event_time"] = {"input": "occurred_at", "status": "unknown"}
    mapping["identity"] = {"strategy": "file_record", "key_fields": [], "scope_fields": []}
    validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize("missing", ["evidence", "timezone", "formats"])
def test_native_time_needs_parse_rule_and_evidence(missing):
    mapping = read(EXAMPLE)
    del mapping["time"]["event_time"][missing]
    with pytest.raises(ValidationError):
        validate_mapping(mapping, SOURCES)


def test_reconstructed_time_needs_method():
    mapping = read(EXAMPLE)
    mapping["time"]["event_time"]["status"] = "reconstructed"
    with pytest.raises(ValidationError):
        validate_mapping(mapping, SOURCES)
    mapping["time"]["event_time"]["method"] = "fixture-clock-correction-v1"
    validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize(
    "change",
    [
        lambda m: m["source"]["columns"].append("unmapped"),
        lambda m: m["rules"].append(copy.deepcopy(m["rules"][0])),
        lambda m: m["rules"][2].update(action="keep", transform="copy"),
        lambda m: m["constants"].update(outcome="unsupported"),
        lambda m: m["constants"].update(event_time="2026-01-01T00:00:00Z"),
        lambda m: m["rules"][3]["options"]["cases"]["ok"].update(outcome="unsupported"),
        lambda m: m["identity"].update(key_fields=["actor"]),
        lambda m: m.update(privacy_policy_version="99.0.0"),
        lambda m: m["target"].update(version="99.0.0"),
        lambda m: m["constants"].pop("event_class"),
        lambda m: m["constants"].update(action_type="email_send"),
    ],
)
def test_mapping_rejects_coverage_privacy_identity_and_vocabulary_errors(change):
    mapping = read(EXAMPLE)
    change(mapping)
    with pytest.raises((AssertionError, ValidationError)):
        validate_mapping(mapping, SOURCES)


def test_transform_options_are_not_arbitrary_code_or_unrelated_parameters():
    mapping = read(EXAMPLE)
    mapping["rules"][2]["options"]["python"] = "import anything"
    with pytest.raises(ValidationError):
        validate_mapping(mapping, SOURCES)
    mapping["rules"][2]["options"] = {"allowed_extensions": ["txt"]}
    with pytest.raises(ValidationError):
        validate_mapping(mapping, SOURCES)


def test_secret_field_cannot_be_reclassified_as_harmless_context():
    mapping = read(EXAMPLE)
    mapping["source"]["columns"].append("access_token")
    mapping["rules"].append(
        {
            "inputs": ["access_token"],
            "category": "client_context",
            "action": "keep",
            "outputs": ["client_browser"],
            "transform": "copy",
            "on_missing": "null",
        }
    )
    with pytest.raises(AssertionError):
        validate_mapping(mapping, SOURCES)


def test_new_categorical_inline_label_uses_existing_contract():
    mapping = read(EXAMPLE)
    mapping["source"]["columns"].append("review")
    mapping["rules"].append(
        {
            "inputs": ["review"],
            "category": "label",
            "action": "drop",
            "outputs": [],
            "reason": "Routed only to labels",
        }
    )
    mapping["labels"] = {
        "target": {
            "contract": "contracts/dataset_labels.odcs.yaml",
            "version": "0.2.0",
            "object": "dataset_labels",
        },
        "inline_fields": [
            {
                "input": "review",
                "label_id": "fixture.review",
                "values": {"yes": "reviewed", "no": "unreviewed"},
            }
        ],
    }
    registry = fixture_registry("event")
    registry["sources"]["fixture_auth"] = registry["sources"].pop("fixture_labels")
    registry["sources"]["fixture_auth"]["labels"][0]["source_field"] = "review"
    validate_mapping(mapping, SOURCES, registry)
    mapping["labels"]["inline_fields"][0]["values"][""] = "unreviewed"
    with pytest.raises(AssertionError):
        validate_mapping(mapping, SOURCES, registry)


def test_registry_definitions_and_privacy_namespaces_are_consistent():
    assert (CONTRACTS / REGISTRY["record_contract"]).resolve() == (
        CONTRACTS / "dataset_labels.odcs.yaml"
    ).resolve()
    assert REGISTRY["record_contract_version"] == LABELS["version"]
    assert set(REGISTRY["sources"]) <= set(SOURCES)
    target_types = {p["name"]: p for p in properties(LABELS, "dataset_labels")}
    allowed_targets = {item["value"] for item in target_types["target_type"]["enum"]}
    for source in REGISTRY["sources"].values():
        ids = [d["label_id"] for d in source["labels"]]
        assert len(ids) == len(set(ids))
        for definition in source["labels"]:
            assert definition["values"]
            assert isinstance(definition["absence_meaning"], str)
            assert definition["absence_meaning"].strip()
            assert set(definition["required_contexts"]) <= allowed_targets
            assert all(
                type(count) is int and count > 0
                for count in definition["required_contexts"].values()
            )
            assert all(isinstance(v, str) for v in definition["values"])
            statuses = next(
                p
                for p in properties(LABELS, "dataset_labels")
                if p["name"] == "verification_status"
            )
            allowed = {entry["value"] for entry in statuses["enum"]}
            for value in definition["values"].values():
                assert isinstance(value["meaning"], str) and value["meaning"].strip()
                assert value["verification_statuses"]
                assert len(value["verification_statuses"]) == len(
                    set(value["verification_statuses"])
                )
                assert set(value["verification_statuses"]) <= allowed
            assert definition["target_type"] in {"event", "account", "session", "scenario"}
    assert POLICY["pseudonymization"]["input"] == [
        "identity_namespace",
        "identifier_type",
        "normalized_value",
    ]
    assert "target_account" not in POLICY["pseudonymization"]["identifier_types"]
    for field in properties(EVENTS, "account_events"):
        for custom in field.get("customProperties", []):
            if custom["property"] == "identifierType":
                assert custom["value"] in POLICY["pseudonymization"]["identifier_types"]
    for contract in (EVENTS, LABELS):
        for obj in contract["schema"]:
            for rule in obj["quality"]:
                assert "cert_r4.2" not in rule.get("query", "")


@pytest.mark.parametrize(
    "destination", ["local_storage", "network_storage", "cloud_storage", "removable_media", None]
)
def test_file_copy_is_not_tied_to_one_dataset_or_destination(destination):
    row = event(
        event_class="resource_activity",
        action_type="file_copy",
        resource_type="file",
        destination_type=destination,
    )
    assert not quality_failures(EVENTS, {"account_events": [row]})


def test_valid_utc_and_optional_source_release():
    row = event(event_time="2026-01-01T00:00:00Z", event_time_status="native")
    assert not quality_failures(EVENTS, {"account_events": [row]})
    assert "source_release" not in row


def test_action_class_vocabulary_is_complete_and_consistent():
    props = {p["name"]: p for p in properties(EVENTS, "account_events")}
    classes = next(
        item["value"]
        for item in EVENTS["customProperties"]
        if item["property"] == "eventClassByAction"
    )
    assert set(classes) == {item["value"] for item in props["action_type"]["enum"]}
    assert set(classes.values()) == {item["value"] for item in props["event_class"]["enum"]}
    ocsf = next(
        item["value"]
        for item in EVENTS["customProperties"]
        if item["property"] == "ocsfActivityByAction"
    )
    assert set(ocsf) == set(classes)
    assert all(re.fullmatch(r"[A-Z][A-Za-z ]+/[A-Z][A-Za-z ]+", value) for value in ocsf.values())
    for action in classes:
        for event_class in set(classes.values()):
            row = event(action_type=action, event_class=event_class)
            if action == "file_copy":
                row["resource_type"] = "file"
            rejected = "q_action_class" in quality_failures(EVENTS, {"account_events": [row]})
            assert rejected == (classes[action] != event_class), (action, event_class)


def test_mapping_schema_vocabularies_match_contracts_and_policy():
    schema = json.loads((CONTRACTS / "mapping.schema.json").read_text(encoding="utf-8"))
    time_statuses = set(schema["$defs"]["timeRule"]["properties"]["status"]["enum"])
    for contract, obj, field in [
        (EVENTS, "account_events", "event_time_status"),
        (EVENTS, "account_events", "observed_at_status"),
        (EVENTS, "account_events", "availability_status"),
        (LABELS, "dataset_labels", "availability_status"),
    ]:
        prop = next(p for p in properties(contract, obj) if p["name"] == field)
        assert {item["value"] for item in prop["enum"]} == time_statuses, field
    actions = schema["properties"]["rules"]["items"]["properties"]["action"]["enum"]
    assert set(actions) == set(POLICY["actions"])


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"account_key": None}, "q_missing_account_reason"),
        ({"event_time_status": "native"}, "q_event_time_status"),
        ({"event_time": "2026-01-01T00:00:00Z"}, "q_event_time_status"),
        ({"observed_at": "2026-01-01T00:00:00Z"}, "q_observed_at_status"),
        ({"observed_at_status": "reconstructed"}, "q_observed_at_status"),
        ({"available_at": "2026-01-01T00:00:00Z"}, "q_available_at_status"),
        ({"completed_record_count": 10}, "q_completed_record_count_stage"),
        ({"recipient_keys": ["a", "b"], "recipient_count": 1}, "q_recipient_count"),
        ({"email_size_bytes": 120}, "q_email_size_scope"),
        ({"stage": "requested", "outcome": "success"}, "q_requested_outcome"),
        (
            {"action_type": "mfa_verify", "event_class": "authentication", "mfa_result": "pass"},
            "q_mfa_result_scope",
        ),
    ],
)
def test_declared_event_quality_checks_reject_inconsistent_records(changes, expected):
    assert expected in quality_failures(EVENTS, {"account_events": [event(**changes)]})


def test_uniqueness_is_checked_across_records():
    assert "q_unique_source_event" in quality_failures(
        EVENTS, {"account_events": [event(), event()]}
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"Is Account Takeover": True},
        {"event_time": "2026-01-01T01:00:00+01:00", "event_time_status": "native"},
        {"event_time": "2026-01-01 00:00:00", "event_time_status": "native"},
        {"round_trip_time_ms": -1},
        {"recipient_keys": ["a", "a"]},
        {"geo_country": "Vietnam"},
        {"logon_type": "Network"},
        {"recipient_scope": "partner"},
        {"auth_factor": "push"},
    ],
)
def test_record_shape_blocks_label_leakage_bad_time_and_invalid_context(changes):
    with pytest.raises(ValidationError):
        validate_record(EVENTS, "account_events", event(**changes))


def test_count_only_and_known_empty_recipient_sets_are_valid():
    for changes in [
        {"recipient_count": 3},
        {"recipient_keys": [], "recipient_count": 0},
        {"email_size_bytes": 120, "email_size_scope": "with_attachments"},
    ]:
        assert not quality_failures(EVENTS, {"account_events": [event(**changes)]})


def test_categorical_account_annotation_and_explicit_target_source():
    rows, links = [annotation()], []
    validate_annotation_links(
        rows, links, fixture_registry(), {("fixture_auth", "account", "a" * 64)}, SOURCES
    )


@pytest.mark.parametrize(
    "issue",
    [
        "missing_subject",
        "extra_subjects",
        "orphan_link",
        "unresolved_subject",
        "unresolved_context",
        "duplicate_context",
        "unknown_value",
        "unknown_time",
    ],
)
def test_annotation_links_and_registry_reject_invalid_assertions(issue):
    rows, links = [annotation()], []
    targets = {("fixture_auth", "account", "a" * 64)}
    if issue == "missing_subject":
        del rows[0]["target_key"]
    elif issue == "extra_subjects":
        rows[0]["subjects"] = ["another-subject"]
    elif issue == "orphan_link":
        links.append(link(label_record_id=ABSENT_LABEL))
    elif issue == "unresolved_subject":
        rows[0]["target_key"] = "missing"
    elif issue == "unresolved_context":
        links.append(link(target_key="missing"))
    elif issue == "duplicate_context":
        links.extend([link(), link()])
    elif issue == "unknown_value":
        rows[0]["label_value"] = "verified_benign"
    else:
        rows[0].update(label_available_at="2026-01-01T00:00:00Z", availability_status="native")
    with pytest.raises((AssertionError, ValidationError)):
        validate_annotation_links(rows, links, fixture_registry(), targets, SOURCES)


def test_cert_negative_rule_is_a_registry_rule_not_a_common_contract_rule():
    rows = [
        annotation(
            "cert_r4.2",
            label_id="cert_r4.2.incident_observable",
            source_release="r4.2",
            verification_status="synthetic_ground_truth",
            label_value="false",
            source_category="1",
            target_source="cert_r4.2",
            target_type="event",
            target_key=E1,
        )
    ]
    links = [
        link(
            "cert_r4.2",
            target_source="cert_r4.2",
            target_type="scenario",
            target_key="s1",
        ),
    ]
    # Structurally valid; the source definition prohibits inventing this negative.
    assert not quality_failures(LABELS, {"dataset_labels": rows, "dataset_label_links": links})
    targets = {("cert_r4.2", "event", E1), ("cert_r4.2", "scenario", "s1")}
    with pytest.raises(AssertionError):
        validate_annotation_links(rows, links, REGISTRY, targets, SOURCES)
    rows[0]["label_value"] = "true"
    validate_annotation_links(rows, links, REGISTRY, targets, SOURCES)
    with pytest.raises(AssertionError):
        validate_annotation_links(rows, [], REGISTRY, targets, SOURCES)


def test_secret_cannot_be_used_as_public_record_identity():
    mapping = read(EXAMPLE)
    mapping["source"]["columns"][0] = "access_token"
    mapping["rules"][0]["inputs"] = ["access_token"]
    mapping["identity"]["key_fields"] = ["access_token"]
    with pytest.raises(AssertionError):
        validate_mapping(mapping, SOURCES)


def test_mapping_set_rejects_duplicate_ids_and_conflicting_identity_rules():
    first = read(EXAMPLE)
    second = copy.deepcopy(first)
    with pytest.raises(AssertionError):
        validate_mapping_set([first, second], SOURCES)
    second["mapping_id"] = "fixture.another-stream"
    second["source"]["resource"] = "another-stream"
    validate_mapping_set([first, second], SOURCES)
    second["rules"][2]["options"]["normalization"] = "ip_address"
    with pytest.raises(AssertionError):
        validate_mapping_set([first, second], SOURCES)


@pytest.mark.parametrize(
    "key,reason,valid",
    [
        (None, None, False),
        (None, "source_absent", True),
        ("a" * 64, None, True),
        ("a" * 64, "source_absent", False),
    ],
)
def test_account_missing_reason_is_consistent_in_both_directions(key, reason, valid):
    failures = quality_failures(
        EVENTS, {"account_events": [event(account_key=key, account_key_missing_reason=reason)]}
    )
    assert ("q_missing_account_reason" not in failures) == valid


def test_recipient_count_sql_runs_on_native_lists_in_parquet(tmp_path):
    path = tmp_path / "recipients.parquet"
    query = next(
        q["query"] for q in EVENTS["schema"][0]["quality"] if q["id"] == "q_recipient_count"
    )
    with duckdb.connect(":memory:") as conn:
        conn.execute("CREATE TABLE recipients (recipient_keys VARCHAR[], recipient_count BIGINT)")
        conn.executemany(
            "INSERT INTO recipients VALUES (?, ?)",
            [
                (None, 3),
                ([], 0),
                (["a", "b"], 2),
                (["a"], 2),
                (["a"], None),
                ([], 1),
            ],
        )
        conn.execute("COPY recipients TO ? (FORMAT PARQUET)", [str(path)])
        assert (
            conn.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchone()[1]
            == "VARCHAR[]"
        )
        assert (
            conn.execute(query.replace("{object}", "read_parquet(?)"), [str(path)]).fetchone()[0]
            == 3
        )


@pytest.mark.parametrize("field", ["event_time", "observed_at", "available_at"])
def test_mapping_cannot_invent_historical_times_as_constants(field):
    mapping = read(EXAMPLE)
    mapping["time"]["available_at"] = {"input": None, "status": "unknown"}
    validate_mapping(mapping, SOURCES)
    mapping["constants"][field] = "2026-01-01T00:00:00Z"
    with pytest.raises(AssertionError):
        validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize(
    "value,status",
    [
        ("true", "source_reported"),
        ("false", "unverified"),
    ],
)
def test_rba_verification_describes_source_evidence_not_a_benign_verdict(value, status):
    row = annotation(
        "rba",
        source_release="1.0.0",
        label_id="rba.account_takeover",
        label_value=value,
        verification_status=status,
        target_source="rba",
        target_type="event",
        target_key=E1,
    )
    validate_annotation_links([row], [], REGISTRY, {("rba", "event", E1)}, SOURCES)
    row["verification_status"] = "independently_verified"
    with pytest.raises(AssertionError):
        validate_annotation_links([row], [], REGISTRY, {("rba", "event", E1)}, SOURCES)


@pytest.mark.parametrize(
    "change",
    [
        {"source_release": None},
        {"source_release": "r3.2"},
        {"label_id": "cert_r4.2.unknown"},
        {"label_id": "rba.account_takeover"},
        {"label_value": "malicious"},
        {"target_type": "account"},
    ],
)
def test_label_registry_gate_rejects_wrong_release_definition_value_or_target(change):
    row = annotation(
        "cert_r4.2",
        source_release="r4.2",
        label_id="cert_r4.2.incident_observable",
        label_value="true",
        verification_status="synthetic_ground_truth",
        source_category="1",
        target_source="cert_r4.2",
        target_type="event",
        target_key=E1,
    )
    links = [link("cert_r4.2", target_source="cert_r4.2", target_type="scenario", target_key="s1")]
    targets = {
        ("cert_r4.2", "event", E1),
        ("cert_r4.2", "account", E1),
        ("cert_r4.2", "scenario", "s1"),
    }
    validate_annotation_links([row], links, REGISTRY, targets, SOURCES)
    row.update(change)
    with pytest.raises(AssertionError):
        validate_annotation_links([row], links, REGISTRY, targets, SOURCES)


def test_cert_user_scenario_requires_one_account_context_without_labeling_its_history():
    row = annotation(
        "cert_r4.2",
        source_release="r4.2",
        label_id="cert_r4.2.insider_scenario",
        label_value="true",
        verification_status="synthetic_ground_truth",
        source_category="1",
        target_source="cert_r4.2",
        target_type="scenario",
        target_key="s1",
    )
    links = [link("cert_r4.2", target_source="cert_r4.2", target_type="account", target_key="a1")]
    targets = {
        ("cert_r4.2", "scenario", "s1"),
        ("cert_r4.2", "account", "a1"),
        ("cert_r4.2", "account", "a2"),
    }
    definition = next(
        d for d in REGISTRY["sources"]["cert_r4.2"]["labels"] if d["label_id"] == row["label_id"]
    )
    assert {"dataset", "user"} <= set(definition["source_record"]["key_fields"])
    validate_annotation_links([row], links, REGISTRY, targets, SOURCES)
    links.append(
        link("cert_r4.2", target_source="cert_r4.2", target_type="account", target_key="a2")
    )
    with pytest.raises(AssertionError):
        validate_annotation_links([row], links, REGISTRY, targets, SOURCES)


def test_verification_can_vary_between_records_when_the_definition_allows_it():
    rows = [
        annotation(),
        annotation(
            label_record_id=L2,
            evidence_ref="opaque:evidence:2",
            verification_status="source_reported",
        ),
    ]
    validate_annotation_links(
        rows, [], fixture_registry(), {("fixture_auth", "account", "a" * 64)}, SOURCES
    )


@pytest.mark.parametrize(
    "issue",
    [
        "constant_identity",
        "scalar_hmac_array",
        "hostname_account",
        "copy_multiple_inputs",
        "secret_clock",
    ],
)
def test_mapping_declaration_rejects_unsafe_identity_transform_or_time(issue):
    mapping = read(EXAMPLE)
    actor = mapping["rules"][2]
    if issue == "constant_identity":
        actor.clear()
        actor.update(
            inputs=["actor"],
            category="account_identifier",
            action="drop",
            outputs=[],
            reason="Not retained",
        )
        mapping["constants"]["account_key"] = "raw-user-id"
    elif issue == "scalar_hmac_array":
        actor.update(outputs=["recipient_keys"])
    elif issue == "hostname_account":
        actor.update(transform="hostname_hmac")
        actor.pop("options")
    elif issue == "copy_multiple_inputs":
        mapping["source"]["columns"].append("second_clock")
        mapping["rules"][1]["inputs"].append("second_clock")
    else:
        mapping["source"]["columns"][2] = "access_token"
        actor.clear()
        actor.update(
            inputs=["access_token"],
            category="provenance",
            action="drop",
            outputs=[],
            reason="Secret dropped",
        )
        mapping["time"]["event_time"] = {"input": "access_token", "status": "unknown"}
    with pytest.raises((AssertionError, ValidationError)):
        validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize("issue", ["swapped_fields", "duplicate_binding", "context_target"])
def test_mapping_declaration_preserves_inline_label_identity(issue):
    mapping = read(EXAMPLE)
    mapping["source"].update(source_id="rba", release="1.0.0")
    mapping["labels"] = {
        "target": {
            "contract": "contracts/dataset_labels.odcs.yaml",
            "version": "0.2.0",
            "object": "dataset_labels",
        },
        "inline_fields": [],
    }
    for column, label_id in [
        ("Is Account Takeover", "rba.account_takeover"),
        ("Is Attack IP", "rba.attack_ip"),
    ]:
        mapping["source"]["columns"].append(column)
        mapping["rules"].append(
            {
                "inputs": [column],
                "category": "label",
                "action": "drop",
                "outputs": [],
                "reason": "Labels only",
            }
        )
        mapping["labels"]["inline_fields"].append(
            {"input": column, "label_id": label_id, "values": {"true": "true", "false": "false"}}
        )
    validate_mapping(mapping, SOURCES)
    bindings = mapping["labels"]["inline_fields"]
    if issue == "swapped_fields":
        bindings[0]["input"], bindings[1]["input"] = bindings[1]["input"], bindings[0]["input"]
    elif issue == "duplicate_binding":
        bindings.append(copy.deepcopy(bindings[0]))
    else:
        mapping["labels"]["target"]["object"] = "dataset_label_links"
    with pytest.raises((AssertionError, ValidationError)):
        validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize(
    "issue",
    [
        "empty_source_key",
        "file_key_fields",
        "unknown_timezone",
        "unknown_method",
        "wrong_event_target",
        "resource_path",
    ],
)
def test_mapping_declaration_schema_rejects_inconsistent_structure(issue):
    mapping = read(EXAMPLE)
    if issue == "empty_source_key":
        mapping["identity"]["key_fields"] = []
    elif issue == "file_key_fields":
        mapping["identity"]["strategy"] = "file_record"
    elif issue == "unknown_timezone":
        mapping["time"]["event_time"] = {
            "input": "occurred_at",
            "status": "unknown",
            "timezone": "UTC",
        }
    elif issue == "unknown_method":
        mapping["time"]["event_time"] = {"input": None, "status": "unknown", "method": "invented"}
    elif issue == "resource_path":
        mapping["source"]["resource"] = "../private.csv"
    else:
        mapping["target"] = {
            "contract": "contracts/dataset_labels.odcs.yaml",
            "version": "0.2.0",
            "object": "dataset_labels",
        }
    schema = json.loads((CONTRACTS / "mapping.schema.json").read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(mapping)


def test_mapping_declaration_supports_recipient_union_with_native_array_and_count():
    mapping = read(EXAMPLE)
    mapping["constants"].update(event_class="communication_activity", action_type="email_send")
    mapping["source"]["columns"][2] = "to"
    mapping["source"]["columns"].append("cc")
    mapping["rules"][2].update(
        inputs=["to", "cc"],
        outputs=["recipient_keys", "recipient_count"],
        transform="email_recipients_hmac",
        options={"delimiter": ";"},
        on_missing="empty_set",
    )
    validate_mapping(mapping, SOURCES)


@pytest.mark.parametrize(
    "transform,output,category,action,event_class,event_action",
    [
        (
            "hostname_hmac",
            "web_domain_key",
            "unstructured_content",
            "derive",
            "web_activity",
            "web_access",
        ),
        (
            "email_address_hmac",
            "sender_key",
            "account_identifier",
            "pseudonymize",
            "communication_activity",
            "email_send",
        ),
    ],
)
def test_fixed_parsers_get_entity_types_from_the_contract(
    transform, output, category, action, event_class, event_action
):
    mapping = read(EXAMPLE)
    mapping["constants"].update(event_class=event_class, action_type=event_action)
    rule = mapping["rules"][2]
    rule.update(transform=transform, outputs=[output], category=category, action=action)
    rule.pop("options")
    validate_mapping_set([mapping], SOURCES)


@pytest.mark.parametrize("path", sorted((ROOT / "mappings").glob("*/*.yaml")), ids=lambda p: p.stem)
def test_each_mapping_names_exactly_one_resource_of_its_manifest(path):
    mapping = read(path)
    manifest = read(ROOT / f"data/sources/{mapping['source']['source_id']}.yaml")
    names = [resource["resource"] for resource in manifest["resources"]]
    assert len(names) == len(set(names))
    assert names.count(mapping["source"]["resource"]) == 1


@pytest.mark.parametrize(("version", "valid"), [("0.6.0", True), ("0.6.1", True), ("0.5.0", False)])
def test_patch_versions_with_the_same_record_structure_remain_valid(version, valid):
    """A PATCH only clarifies descriptions, so records written under 0.6.0 still conform."""
    row = event(schema_version=version)
    if valid:
        validate_record(EVENTS, "account_events", row)
    else:
        with pytest.raises(ValidationError):
            validate_record(EVENTS, "account_events", row)
