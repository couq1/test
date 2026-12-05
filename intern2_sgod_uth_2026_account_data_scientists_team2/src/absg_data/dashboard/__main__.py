"""Build the static dashboard from the current published mart.

python -m absg_data.dashboard --root . --out reports/dashboard/index.html
"""

import argparse
from pathlib import Path

from absg_data.dashboard.marts import open_mart
from absg_data.dashboard.render import render_html
from absg_data.dashboard.views import build
from absg_data.storage.files import atomic_text
from absg_data.storage.provenance import utc_now


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the EDA dashboard from the mart.")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("reports/dashboard/index.html"))
    parser.add_argument("--run-id", help="Pinned mart run; defaults to the current pointer.")
    arguments = parser.parse_args()
    mart = open_mart(arguments.root, arguments.run_id)
    try:
        page = render_html(build(mart, arguments.root), utc_now())
    finally:
        mart.connection.close()
    atomic_text(arguments.out, page)
    print(f"{arguments.out} ({mart.run_id})")


if __name__ == "__main__":
    main()
