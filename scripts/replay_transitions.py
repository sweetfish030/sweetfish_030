from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def convert_logs_to_steps(items: list[dict]) -> list[dict]:
    return [{"i": idx, "record": rec} for idx, rec in enumerate(items)]


def _format_step_line(idx: int, rec: dict) -> str:
    step = rec.get("step", idx)
    ts = rec.get("timestamp", "")
    prev_state = rec.get("previous_state", "?")
    next_state = rec.get("next_state", "?")
    event = rec.get("event", "?")
    cmd = rec.get("command", "?")
    reason = rec.get("reason_code", "")
    speed = rec.get("allowed_speed_ratio", "")

    is_alert = (
        next_state == "안전정지"
        or prev_state == "안전정지"
        or cmd == "STOP"
        or any(
            k in str(event).lower() or k in str(reason).lower()
            for k in ("stop", "fail", "timeout", "low", "block", "error")
        )
    )
    marker = "[ALERT/STOP]" if is_alert else "[STEP]      "
    speed_part = f" speed={speed}" if speed != "" else ""
    reason_part = f" reason={reason}" if reason else ""
    ts_part = f" ({ts})" if ts else ""
    return (
        f"{marker} step={step}: {prev_state} -> {next_state} | "
        f"cmd={cmd} | event={event}{speed_part}{reason_part}{ts_part}"
    )


def print_summary(items: list[dict], steps: list[dict], step_by_step: bool = False) -> dict:
    scenario_id = items[0].get("scenario_id", "UNKNOWN") if items else "UNKNOWN"
    print(f"=== Transition Replay: scenario={scenario_id} (records={len(items)}) ===")
    for item in steps:
        idx = item.get("i", 0)
        rec = item.get("record", {})
        print(_format_step_line(idx, rec))
        if step_by_step and idx < len(steps) - 1:
            try:
                input("  [Enter로 다음 단계 재생, Ctrl+C로 종료] ")
            except (EOFError, KeyboardInterrupt):
                print("\\n[중단됨]")
                break

    print(f"total_records={len(items)} steps={len(steps)}")
    return {"output_rows": len(items), "step_count": len(steps)}


def replay(log_path: Path, step_by_step: bool = False) -> dict:
    items = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    steps = convert_logs_to_steps(items)
    return print_summary(items, steps, step_by_step=step_by_step)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay state transition JSONL logs step by step")
    parser.add_argument("log_jsonl", type=Path, help="Path to transition log .jsonl file")
    parser.add_argument("--step", action="store_true", help="Pause step-by-step for interactive playback")
    args = parser.parse_args(argv)
    replay(args.log_jsonl, step_by_step=args.step)
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python replay_transitions.py <log_jsonl> [--step]")
        sys.exit(1)
    sys.exit(main())
