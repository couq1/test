"""Curate development data and freeze research evidence."""

import argparse
from pathlib import Path

from absg_data.research.preparation import curate, freeze


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--source", required=True)
    parser.add_argument("--curated-run", required=True)
    parser.add_argument(
        "--snapshot-manifest",
        type=Path,
        help="Pin a specific completed B7 manifest instead of resolving current.",
    )
    parser.add_argument("--prereg-run")
    parser.add_argument("--protocol", type=Path, help="Source protocol, relative to the project")
    parser.add_argument("--audit", type=Path, help="Source audit, relative to the project")
    parser.add_argument("--temp-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    curated = curate(
        args.root,
        args.source,
        args.curated_run,
        args.temp_dir,
        snapshot_manifest=args.snapshot_manifest,
    )
    print({"curated": curated["run_id"], "counts": curated["counts"]}, flush=True)
    if args.prereg_run:
        frozen = freeze(
            args.root,
            args.source,
            args.curated_run,
            args.prereg_run,
            protocol_path=args.protocol,
            audit_path=args.audit,
        )
        print({"preregistered": frozen["run_id"], "frozen_at": frozen["frozen_at"]}, flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
