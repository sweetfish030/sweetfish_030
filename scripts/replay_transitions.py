import json
import sys
from pathlib import Path


def convert_logs_to_steps(items: list[dict]) -> list[dict]:
    return [{"i": idx, "record": rec} for idx, rec in enumerate(items)]


def print_summary(items: list[dict], steps: list[dict]) -> dict:
    print(f"total_records={len(items)} steps={len(steps)}")
    return {"output_rows": len(items), "step_count": len(steps)}


def replay(log_path: Path) -> dict:
    items = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    steps = convert_logs_to_steps(items)
    return print_summary(items, steps)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python replay_transitions.py <log_jsonl>")
        sys.exit(1)
    replay(Path(sys.argv[1]))
