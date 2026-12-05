"""Command-line boundary for batch ingestion; domain operations live in packages."""

import argparse
from pathlib import Path

from absg_data.infrastructure.database import DEFAULT_MEMORY, DEFAULT_THREADS
from absg_data.jobs.ingest import (
    DEFAULT_BATCH_ROWS,
    MAX_REJECTED_FRACTION,
    error_code,
    ingest,
    log_event,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest one declared source resource.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--purpose", choices=("research", "events"), default="research")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--input", "--csv", dest="input", type=Path)
    parser.add_argument("--temp-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--run-id")
    parser.add_argument("--resume", action="store_true", help="Reuse valid batch checkpoints.")
    parser.add_argument("--batch-rows", type=int, default=DEFAULT_BATCH_ROWS)
    parser.add_argument("--memory", default=DEFAULT_MEMORY)
    parser.add_argument("--threads", type=int, default=DEFAULT_THREADS)
    parser.add_argument("--max-temp-size", help="Explicit DuckDB spill limit, for example 40GB.")
    parser.add_argument("--max-rejected-fraction", type=float, default=MAX_REJECTED_FRACTION)
    parser.add_argument(
        "--allow-uncommitted-rule",
        action="store_true",
        help="Publish although the split rule is not committed; recorded in the manifest.",
    )
    arguments = parser.parse_args(argv)
    try:
        ingest(
            arguments.root,
            arguments.mapping,
            cache=arguments.cache,
            csv_path=arguments.input,
            temp_dir=arguments.temp_dir,
            limit=arguments.limit,
            run_id=arguments.run_id,
            resume=arguments.resume,
            batch_rows=arguments.batch_rows,
            memory=arguments.memory,
            threads=arguments.threads,
            max_temp_size=arguments.max_temp_size,
            max_rejected_fraction=arguments.max_rejected_fraction,
            require_committed_rule=not arguments.allow_uncommitted_rule,
            purpose=arguments.purpose,
        )
    except Exception as error:
        log_event("job_failed", error_class=type(error).__name__, error_code=error_code(error))
        return 1
    return 0
