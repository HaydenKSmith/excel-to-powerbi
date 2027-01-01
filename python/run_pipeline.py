"""Command-line entry point for the pandas reference pipeline.

Example:
    python -m python.run_pipeline
    python -m python.run_pipeline --workbook sample_data/field_service_jobs.xlsx --output output
"""

from __future__ import annotations

import argparse
from pathlib import Path

from python.clean_jobs import build_model, write_outputs

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ROOT / "sample_data" / "field_service_jobs.xlsx"
DEFAULT_OUTPUT = ROOT / "output"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean the field-service workbook into a star schema.")
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    tables = build_model(args.workbook)
    write_outputs(tables, args.output)
    fact = tables["FactJob"]
    snapshot = tables["_snapshot"]["as_of_date"].iloc[0]
    print(f"Wrote {len(fact)} jobs to {args.output}")
    print(f"Backlog snapshot date: {snapshot}")
    print(f"Open jobs: {int(fact['is_open'].sum())}")
    print(f"Closed jobs: {int(fact['is_closed'].sum())}")


if __name__ == "__main__":
    main()
