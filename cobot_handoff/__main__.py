from __future__ import annotations

import argparse
from pathlib import Path
import sys

from . import PROJECT_ROOT
from .approach import run_approach_sweep
from .cell import run_cell_check
from .scenarios import generate_scenarios, run_scenario


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cobot_handoff")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_cell = subparsers.add_parser("cell", help="Run workcell check")
    p_cell.add_argument("--steps", type=int, default=200)

    p_gen = subparsers.add_parser("generate", help="Generate scenarios")
    p_gen.add_argument("--seed", type=int, default=20260811)

    p_run = subparsers.add_parser("run", help="Run scenarios")
    p_run.add_argument("scenario_path", nargs="?")
    p_run.add_argument("--seed", type=int, default=20260811)
    p_run.add_argument("--scenarios", type=str, default="")
    p_run.add_argument("--scenario-dir", type=str, default="scenarios")
    p_run.add_argument("--log-dir", type=str, default="")
    p_run.add_argument("--person-threshold", type=float, default=None)
    p_run.add_argument("--controller", type=str, default="controller")
    p_run.add_argument("--dry-run", action="store_true")

    p_app = subparsers.add_parser("approach", help="Run approach speed/distance sweep")
    p_app.add_argument("--out", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "cell":
        log_file, summary = run_cell_check(steps=args.steps)
        print(f"cell log={log_file}")
        print(summary)
        return 0

    if args.command == "generate":
        out_dir = generate_scenarios(seed=args.seed)
        print(f"generated scenarios: seed={args.seed}, dir={out_dir}")
        return 0

    if args.command == "run":
        if args.scenarios:
            names = [s.strip() for s in args.scenarios.split(",") if s.strip()]
            base_dir = Path(args.scenario_dir)
            if not base_dir.is_absolute():
                base_dir = PROJECT_ROOT / base_dir
            paths = [base_dir / f"{name}.json" for name in names]
        elif args.scenario_path:
            paths = [Path(args.scenario_path)]
        else:
            parser.error("run requires scenario_path or --scenarios")
            return 2

        log_dir = Path(args.log_dir) if args.log_dir else None
        total_violations = 0
        normal_total = 0
        normal_completed = 0
        failure_total = 0
        failure_stopped = 0

        for p in paths:
            res = run_scenario(
                p,
                log_dir=log_dir,
                person_threshold=args.person_threshold,
                controller_name=args.controller,
                dry_run=args.dry_run,
            )
            for line in res["cli_lines"]:
                print(line)

            summary = res["summary"]
            total_violations += summary.total_violations
            if summary.scenario_id.startswith("N"):
                normal_total += 1
                if summary.completed:
                    normal_completed += 1
            elif summary.scenario_id.startswith("F"):
                failure_total += 1
                if summary.reached_safe_stop:
                    failure_stopped += 1

        print(f"safety violations: {total_violations}")
        print(f"normal completed: {normal_completed}/{normal_total}")
        print(f"failure stopped: {failure_stopped}/{failure_total}")
        return 0

    if args.command == "approach":
        out_file = run_approach_sweep(out_path=args.out)
        print(f"approach sweep finished: out={out_file}")
        return 0

    print(f"subcommand={args.command} not implemented yet")
    return 1


if __name__ == "__main__":
    sys.exit(main())