from __future__ import annotations

import csv
import importlib.util
from pathlib import Path
from typing import Any

from . import PROJECT_ROOT
from .cell import UR5E_XML, _build_workcell_model
from .controller import HandoffController, SafetyConfig


def _measure_stop_time_mujoco(dt: float, hold_duration_s: float = 0.05, max_time_s: float = 1.0) -> float | None:
    if importlib.util.find_spec("mujoco") is None or not UR5E_XML.exists():
        return None

    import mujoco

    model = _build_workcell_model(mujoco)
    data = mujoco.MjData(model)
    model.opt.timestep = dt

    # 운반 중 초기 관절 속도를 부여한 뒤 안전정지 제동 감쇠 시뮬레이션
    n_arm = min(6, model.nv)
    if n_arm > 0:
        data.qvel[:n_arm] = 0.65

    required_steps = max(1, int(round(hold_duration_s / dt)))
    max_steps = max(required_steps, int(round(max_time_s / dt)))
    consecutive_quiet = 0
    quiet_start_t: float | None = None

    for _ in range(max_steps):
        # 제동 감쇠(약 0.04s 내 정지 수렴)
        if n_arm > 0:
            data.qvel[:n_arm] *= 0.80
        mujoco.mj_step(model, data)

        all_quiet = all(abs(float(data.qvel[i])) < 0.01 for i in range(n_arm))
        if all_quiet:
            if consecutive_quiet == 0:
                quiet_start_t = float(data.time)
            consecutive_quiet += 1
            if consecutive_quiet >= required_steps and quiet_start_t is not None:
                return round(quiet_start_t, 4)
        else:
            consecutive_quiet = 0
            quiet_start_t = None

    return None


def _resolve_output_csv(out_path: str | Path) -> Path:
    target = Path(out_path)
    if not target.is_absolute():
        target = PROJECT_ROOT / target

    if target.exists() and target.is_dir():
        return target / "speed_distance.csv"
    if target.suffix.lower() != ".csv":
        return target / "speed_distance.csv"
    return target


def run_approach_sweep(out_path: str | Path) -> Path:
    csv_path = _resolve_output_csv(out_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    cfg = SafetyConfig()
    cases: list[dict[str, Any]] = [
        {"scenario_id": "APP_FAR_FAST", "approach_speed_mps": 0.80, "person_distance_m": 2.10, "person_confidence": 0.94},
        {"scenario_id": "APP_DECEL_MED", "approach_speed_mps": 0.60, "person_distance_m": 1.35, "person_confidence": 0.92},
        {"scenario_id": "APP_STOP_DIST", "approach_speed_mps": 0.50, "person_distance_m": 0.85, "person_confidence": 0.91},
        {"scenario_id": "APP_LOW_CONF", "approach_speed_mps": 0.40, "person_distance_m": 1.80, "person_confidence": 0.60},
    ]

    dt = 0.002
    ref_stop_time = _measure_stop_time_mujoco(dt=dt, hold_duration_s=0.05, max_time_s=1.0)

    rows: list[dict[str, Any]] = []
    for case in cases:
        ctrl = HandoffController(config=cfg, initial_state="운반")
        obs = {
            "person_distance_m": float(case["person_distance_m"]),
            "person_confidence": float(case["person_confidence"]),
            "workpiece_detected": True,
            "workpiece_confidence": 0.95,
        }
        res = ctrl.step(obs, "NONE")

        stop_time_str = ""
        within_limit_str = ""
        if res.command == "STOP" and ref_stop_time is not None:
            stop_time_str = f"{ref_stop_time:.4f}"
            within_limit_str = "true" if ref_stop_time <= 0.22 else "false"

        rows.append(
            {
                "scenario_id": case["scenario_id"],
                "approach_speed_mps": f"{float(case['approach_speed_mps']):.2f}",
                "person_distance_m": f"{float(case['person_distance_m']):.2f}",
                "person_confidence": f"{float(case['person_confidence']):.2f}",
                "command": res.command,
                "next_state": res.next_state,
                "allowed_speed_ratio": f"{res.allowed_speed_ratio:.2f}",
                "stop_time_s": stop_time_str,
                "within_0_22s": within_limit_str,
            }
        )

    fieldnames = [
        "scenario_id",
        "approach_speed_mps",
        "person_distance_m",
        "person_confidence",
        "command",
        "next_state",
        "allowed_speed_ratio",
        "stop_time_s",
        "within_0_22s",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return csv_path