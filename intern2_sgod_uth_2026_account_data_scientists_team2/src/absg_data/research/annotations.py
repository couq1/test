"""Annotations: inline label columns and labels matched from a separate resource.

Annotations target accepted events only. Matching runs on raw source keys inside the intake
job, before identifiers are pseudonymized. Counts of unmatched, ambiguous and lost labels are
returned so that no label evidence disappears silently.
"""

from __future__ import annotations

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.mapping import SQL_TYPES, manifest_resource
from absg_data.ingestion.readers import load_csv
from absg_data.research.specifications import ResearchSpec
from absg_data.storage.files import sha256
from absg_data.storage.layout import Layout

EXTERNAL_TARGETS = "external_label_targets"


def label_relation_name(resource: str) -> str:
    return f"label_rows_{resource}"


def register_label_resources(
    connection: DuckDBPyConnection, layout: Layout, declaration: ResearchSpec
) -> list[dict]:
    """Expose each external label resource as a view, after verifying its fingerprint."""
    references = []
    for definition in declaration.external_labels():
        derivation = definition["derivation"]
        resource = manifest_resource(declaration.source_manifest, derivation["label_resource"])
        path = layout.inputs / resource["path"]
        if sha256(path) != resource["sha256"] or path.stat().st_size != resource["size_bytes"]:
            raise ValueError("label_fingerprint_mismatch")
        rejected = load_csv(
            connection,
            label_relation_name(derivation["label_resource"]),
            path,
            derivation["reader"],
            derivation["columns"],
            f"label_rejects_{derivation['label_resource']}",
            temporary=True,
        )
        if rejected:
            raise ValueError("malformed_label_record")
        references.append(
            {
                "resource": derivation["label_resource"],
                "path": resource["path"],
                "sha256": resource["sha256"],
                "size_bytes": resource["size_bytes"],
            }
        )
    return references


def match_external_labels(connection: DuckDBPyConnection, declaration: ResearchSpec) -> list[dict]:
    """Build `external_label_targets` from label rows that match exactly one source event."""
    connection.execute(
        f"CREATE OR REPLACE TEMP TABLE {EXTERNAL_TARGETS} (label_id VARCHAR, label_value VARCHAR, "
        "verification_status VARCHAR, evidence_ref VARCHAR, event_rn BIGINT)"
    )
    statistics = []
    for definition in declaration.external_labels():
        derivation = definition["derivation"]
        label_rows = ident(label_relation_name(derivation["label_resource"]))
        condition = " AND ".join(
            f"l.{ident(label_column)}=s.{ident(event_column)}"
            for label_column, event_column in derivation["match"].items()
        )
        # Inner join first so the small label side is the hash build side of a large scan.
        connection.execute(
            "CREATE OR REPLACE TEMP TABLE label_hits AS SELECT l.rn AS label_rn, "
            f"s.rn AS event_rn FROM source_rows s JOIN {label_rows} l ON {condition}"
        )
        connection.execute(
            "CREATE OR REPLACE TEMP TABLE label_matches AS SELECT l.rn AS label_rn, "
            "count(h.event_rn) AS matches, min(h.event_rn) AS event_rn "
            f"FROM {label_rows} l LEFT JOIN label_hits h ON h.label_rn=l.rn GROUP BY l.rn"
        )
        value = derivation["value"]
        verification = definition["values"][value]["verification_statuses"][0]
        evidence = f"{literal(derivation['label_resource'] + ':')} || CAST(label_rn AS VARCHAR)"
        connection.execute(
            f"INSERT INTO {EXTERNAL_TARGETS} SELECT {literal(definition['label_id'])},"
            f"{literal(value)},{literal(verification)},{evidence},event_rn "
            "FROM label_matches WHERE matches=1"
        )
        rows, unique, unmatched, ambiguous = fetch_required_row(
            connection.execute(
                "SELECT count(*),count(*) FILTER (WHERE matches=1),"
                "count(*) FILTER (WHERE matches=0),count(*) FILTER (WHERE matches>1) "
                "FROM label_matches"
            )
        )
        statistics.append(
            {
                "label_id": definition["label_id"],
                "label_rows": rows,
                "matched_unique": unique,
                "unmatched": unmatched,
                "ambiguous": ambiguous,
            }
        )
    return statistics


def _inline_value_sql(binding: dict) -> str:
    token = ident(binding["input"])
    cases = " ".join(
        f"WHEN r.{token}={literal(raw)} THEN {literal(normalized)}"
        for raw, normalized in binding["values"].items()
    )
    return f"CASE {cases} END"


def _record_fields(declaration: ResearchSpec, values: dict[str, str]) -> str:
    return ",".join(
        f"CAST({values.get(p['name'], 'NULL')} AS {SQL_TYPES[p['logicalType']]}) "
        f"AS {ident(p['name'])}"
        for p in declaration.label_contract["schema"][0]["properties"]
    )


def _common_values(declaration: ResearchSpec, label_id: str, evidence: str) -> dict[str, str]:
    return {
        "source": "e.source",
        "label_record_id": (
            "left(sha256(CAST(json_array(e.source,e.source_release,"
            f"{literal(label_id)},{evidence},'event',e.source,e.event_id) AS VARCHAR)),32)"
        ),
        "schema_version": literal(declaration.label_contract["version"]),
        "source_release": "e.source_release",
        "mapping_version": "e.mapping_version",
        "label_id": literal(label_id),
        "target_source": "e.source",
        "target_type": "'event'",
        "target_key": "e.event_id",
        "evidence_ref": evidence,
        "availability_status": "'unknown'",
    }


def annotation_selects(declaration: ResearchSpec) -> list[str]:
    """SELECTs over the current `transformed` batch; each adds the event's `_partition`."""
    definitions = declaration.label_definitions()
    selects = []
    for binding in declaration.inline_labels():
        label_id = binding["label_id"]
        value = _inline_value_sql(binding)
        verification = (
            "CASE "
            + " ".join(
                f"WHEN ({value})={literal(normalized)} THEN "
                f"{literal(entry['verification_statuses'][0])}"
                for normalized, entry in definitions[label_id]["values"].items()
            )
            + " END"
        )
        values = _common_values(declaration, label_id, "e.raw_ref")
        values.update(label_value=value, verification_status=verification)
        selects.append(
            f"SELECT {_record_fields(declaration, values)},e._partition FROM transformed e "
            "JOIN source_rows r ON e._order=r.rn WHERE e._error IS NULL"
        )
    for definition in declaration.external_labels():
        values = _common_values(declaration, definition["label_id"], "x.evidence_ref")
        values.update(label_value="x.label_value", verification_status="x.verification_status")
        selects.append(
            f"SELECT {_record_fields(declaration, values)},e._partition FROM transformed e "
            f"JOIN {EXTERNAL_TARGETS} x ON e._order=x.event_rn "
            f"WHERE e._error IS NULL AND x.label_id={literal(definition['label_id'])}"
        )
    return selects


def stage_annotations(connection: DuckDBPyConnection, declaration: ResearchSpec) -> None:
    """Create `labels_stage` for the current batch.

    Inline labels give one row per label and event, so a batch can exceed memory; like
    `transformed` it is a work-database table, stored compressed rather than spilled raw.
    """
    selects = annotation_selects(declaration)
    if selects:
        connection.execute("CREATE OR REPLACE TABLE labels_stage AS " + " UNION ALL ".join(selects))
        return
    empty = _record_fields(declaration, {})
    connection.execute(
        f"CREATE OR REPLACE TABLE labels_stage AS SELECT {empty},"
        "CAST(NULL AS VARCHAR) AS _partition WHERE false"
    )


def lost_labels(connection: DuckDBPyConnection, declaration: ResearchSpec) -> list[dict]:
    """Label assertions whose target event was rejected in the current batch.

    A value whose registry verification statuses are all `unverified` asserts nothing, so its
    loss is recorded only; losing any other value removes ground truth.
    """
    definitions = declaration.label_definitions()
    lost = []

    def record(label_id: str, rows: list[tuple]) -> None:
        values = definitions[label_id]["values"]
        for value, records in rows:
            statuses = values.get(value, {}).get("verification_statuses", [])
            lost.append(
                {
                    "label_id": label_id,
                    "value": value,
                    "records": records,
                    "evidence": value is None or any(s != "unverified" for s in statuses),
                }
            )

    for binding in declaration.inline_labels():
        record(
            binding["label_id"],
            connection.execute(
                f"SELECT {_inline_value_sql(binding)} AS value,count(*) FROM transformed e JOIN "
                "source_rows r ON e._order=r.rn WHERE e._error IS NOT NULL GROUP BY 1 ORDER BY 1"
            ).fetchall(),
        )
    for definition in declaration.external_labels():
        record(
            definition["label_id"],
            connection.execute(
                f"SELECT x.label_value,count(*) FROM transformed e JOIN {EXTERNAL_TARGETS} x "
                f"ON e._order=x.event_rn WHERE e._error IS NOT NULL "
                f"AND x.label_id={literal(definition['label_id'])} GROUP BY 1 ORDER BY 1"
            ).fetchall(),
        )
    return lost


def merge_lost(totals: list[dict], batch: list[dict]) -> list[dict]:
    merged: dict[tuple, dict] = {(x["label_id"], x["value"]): dict(x) for x in totals}
    for item in batch:
        key = (item["label_id"], item["value"])
        if key in merged:
            merged[key]["records"] += item["records"]
        else:
            merged[key] = dict(item)
    return sorted(merged.values(), key=lambda x: (x["label_id"], str(x["value"])))
