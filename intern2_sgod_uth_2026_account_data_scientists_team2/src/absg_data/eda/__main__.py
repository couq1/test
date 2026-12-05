"""Execute an EDA notebook with a fresh kernel and save its outputs."""

from pathlib import Path

from absg_data.eda.results import execute


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Execute an EDA notebook and keep its outputs.")
    parser.add_argument("notebook", type=Path)
    parser.add_argument("--timeout", type=int, help="Seconds per cell; no limit by default.")
    arguments = parser.parse_args(argv)
    execute(arguments.notebook.resolve(), arguments.timeout)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
