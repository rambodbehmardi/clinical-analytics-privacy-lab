"""Command-line interface for the synthetic fast path."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from clinical_privacy_lab.pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clinical-privacy-lab",
        description="Run the synthetic clinical analytics privacy lab.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run", help="run the complete fast path")
    run_parser.add_argument("--db", type=Path, required=True)
    run_parser.add_argument("--output", type=Path, required=True)
    run_parser.add_argument("--audit", type=Path, required=True)
    run_parser.add_argument("--patients", type=int, default=240)
    run_parser.add_argument("--seed", type=int, default=2026)
    run_parser.add_argument("--k", type=int, default=5)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "run":
        parser.error("unsupported command")
    summary = run_pipeline(
        database_path=args.db,
        public_output_path=args.output,
        audit_output_path=args.audit,
        patient_count=args.patients,
        seed=args.seed,
        k_threshold=args.k,
    )
    print(json.dumps(summary.to_dict(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
