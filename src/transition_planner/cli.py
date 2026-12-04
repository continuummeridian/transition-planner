"""Command-line interface: ``tp``."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from . import __version__
from .io import CaseLoadError, load_case, to_csv, to_gantt, to_json, to_markdown
from .planner import Planner, Weights


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tp", description="Plan a standards transition.")
    p.add_argument("--version", action="version", version=f"transition-planner {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan", help="generate a migration plan for a case file")
    pl.add_argument("case")
    pl.add_argument("--start", type=date.fromisoformat, default=None, help="plan start date (YYYY-MM-DD)")
    pl.add_argument("--capacity", type=float, default=5.0, help="person-days per week (default 5)")
    pl.add_argument("--format", choices=["markdown", "gantt", "csv", "json"], default="markdown")
    pl.add_argument("--weights", default=None, help="impact,exposure,deadline e.g. 0.5,0.3,0.2")
    pl.add_argument("--top", type=int, default=15, help="tasks to list in markdown output")
    args = p.parse_args(argv)

    try:
        case = load_case(args.case)
    except (CaseLoadError, FileNotFoundError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    weights = None
    if args.weights:
        try:
            weights = Weights(*[float(x) for x in args.weights.split(",")])
        except (TypeError, ValueError) as exc:
            print(f"error: --weights: {exc}", file=sys.stderr)
            return 2

    plan = Planner(weights=weights, capacity_per_week=args.capacity).plan(case, args.start or date.today())
    render = {
        "markdown": lambda pl: to_markdown(pl, args.top),
        "gantt": to_gantt,
        "csv": to_csv,
        "json": to_json,
    }[args.format]
    out = render(plan)
    sys.stdout.write(out if out.endswith("\n") else out + "\n")
    return 0 if plan.fits_deadline else 3


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
