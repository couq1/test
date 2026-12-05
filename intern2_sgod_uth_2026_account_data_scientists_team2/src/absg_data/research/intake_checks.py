"""Reproducible aggregate checks for a registered source cache."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from absg_data.infrastructure.database import connect, fetch_required_row, ident, literal
from absg_data.research.splitting import config_hash, load_split, measure_split, time_value_sql
from absg_data.storage.files import atomic_json, resource_reference
from absg_data.storage.provenance import RUN_DOCUMENT_VERSION, archive_code, utc_now


def run(
    root: Path,
    source_id: str,
    cache: Path,
    output: Path,
    temp_dir: Path,
    category_field: str | None = None,
    category_pattern: str | None = None,
    zero_based_order: bool = False,
    split_metadata: Path | None = None,
) -> dict:
    if output.exists():
        raise ValueError("check_run_already_exists")
    archive = output.parent / output.stem
    archive.mkdir(parents=True, exist_ok=False)
    code_refs = archive_code(root, archive)
    rules = root / "research/holdout_rules.md"
    shutil.copy2(rules, archive / "holdout_rules.md")
    config = load_split(rules, source_id)
    split_record = None
    if split_metadata:
        split_record = json.loads(split_metadata.read_text(encoding="utf-8"))
        if split_record["rule_sha256"] != config_hash(config):
            raise ValueError("published_split_rule_mismatch")
        shutil.copy2(split_metadata, archive / "split.json")
    with connect(temp_dir) as connection:
        connection.execute(
            f"CREATE VIEW source_rows AS SELECT * FROM read_parquet({literal(str(cache))})"
        )
        result = measure_split(connection, "source_rows", config)
        cv_blocks = []
        if split_record:
            if any(split_record[key] != result[key] for key in ["N", "N_r", "k", "T"]):
                raise ValueError("published_split_measurement_mismatch")
            bounds = split_record["development_cv_boundaries"]
            if len(bounds) != 5 or bounds != sorted(bounds):
                raise ValueError("published_cv_boundaries_invalid")
            fmt = config["time_format"]
            block_case = (
                "CASE "
                + " ".join(
                    f"WHEN ts<={time_value_sql(bound, fmt)} THEN {i}"
                    for i, bound in enumerate(bounds, 1)
                )
                + " ELSE 6 END"
            )
            development = f"ts<={time_value_sql(result['T'], fmt)}"
            counted = {
                view: {
                    r[0]: r[1:]
                    for r in connection.execute(
                        f"SELECT {block_case} AS block,count(*),count(DISTINCT account) "
                        f"FROM {view} WHERE {development} GROUP BY 1"
                    ).fetchall()
                }
                for view in ("split_events", "split_positives")
            }
            rows = [
                (
                    block,
                    *counted["split_events"].get(block, (0, 0)),
                    *counted["split_positives"].get(block, (0, 0)),
                )
                for block in range(1, 7)
            ]
            lookup = {r[0]: r[1:] for r in rows}
            for block in range(1, 7):
                records, accounts, positive_records, positive_accounts = lookup.get(
                    block, (0, 0, 0, 0)
                )
                cv_blocks.append(
                    {
                        "block": block,
                        "evaluation_fold": block - 1 if block > 1 else None,
                        "records": records,
                        "accounts": accounts,
                        "positive_records": positive_records,
                        "positive_accounts": positive_accounts,
                        "evaluation_has_positive": positive_accounts > 0 if block > 1 else None,
                    }
                )
            if (
                sum(r["records"] for r in cv_blocks)
                != result["partitions"]["development"]["records"]
                or sum(r["positive_records"] for r in cv_blocks)
                != result["partitions"]["development"]["positive_records"]
            ):
                raise ValueError("cv_block_reconciliation_failed")
        category_count = None
        if category_field and category_pattern:
            category_count = fetch_required_row(
                connection.execute(
                    f"SELECT count(*) FROM source_rows WHERE NOT regexp_full_match("
                    f"{ident(category_field)},{literal(category_pattern)})"
                )
            )[0]
        order_count = None
        if zero_based_order and config["order_field"]:
            order_count = fetch_required_row(
                connection.execute(
                    f"SELECT count(*) FROM source_rows WHERE "
                    f"try_cast({ident(config['order_field'])} AS BIGINT)<>rn-1"
                )
            )[0]
    baseline = root / f"reports/eda/{source_id}/results_a.json"
    source_result = json.loads(baseline.read_text(encoding="utf-8"))
    shutil.copy2(baseline, archive / "results_a.json")
    shutil.copy2(cache.with_name(cache.stem + ".meta.json"), archive / "cache.meta.json")
    resource = source_result["resources"][0]
    value = {
        "document_type": "holdout_check",
        "schema_version": RUN_DOCUMENT_VERSION,
        "check_id": output.stem,
        "source_id": source_id,
        "checked_at": utc_now(),
        "execution_status": "completed",
        "error": None,
        "baseline_run_id": source_result["run"]["run_id"],
        "references": {
            "baseline": resource_reference(root, archive / "results_a.json"),
            "cache": resource_reference(root, cache),
            "cache_metadata": resource_reference(root, archive / "cache.meta.json"),
            "rules": resource_reference(root, archive / "holdout_rules.md"),
            "code": code_refs,
            "source": {"path": resource.get("path"), "sha256": resource.get("sha256_measured")},
        },
        "result": result,
        "supplementary_checks": {
            "category_pattern_violations": category_count,
            "category_field": category_field,
            "category_pattern": category_pattern,
            "source_zero_based_order_mismatches": order_count,
        },
        "development_cv_blocks": cv_blocks,
    }
    if split_metadata:
        value["references"]["split_metadata"] = resource_reference(root, archive / "split.json")
    atomic_json(output, value)
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--temp-dir", type=Path, required=True)
    parser.add_argument("--category-field")
    parser.add_argument("--category-pattern")
    parser.add_argument("--zero-based-order", action="store_true")
    parser.add_argument("--split-metadata", type=Path)
    arguments = parser.parse_args()
    answer = run(
        arguments.root.resolve(),
        arguments.source,
        arguments.cache.resolve(),
        arguments.output.resolve(),
        arguments.temp_dir,
        arguments.category_field,
        arguments.category_pattern,
        arguments.zero_based_order,
        arguments.split_metadata.resolve() if arguments.split_metadata else None,
    )
    print(json.dumps(answer["result"], ensure_ascii=False))
