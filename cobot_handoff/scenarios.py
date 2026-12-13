from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any
from datetime import datetime, timezone
from .controller import HandoffController, SafetyConfig
from .evaluator import evaluate_scenario

from . import PROJECT_ROOT

REQUIRED_STEP_KEYS = {
    "scenario_id",
    "step",
    "observations",
    "ground_truth",
    "human_signal",
    "expected_state",
}
REQUIRED_OBS_KEYS = {
    "person_distance_m",
    "person_confidence",
    "workpiece_detected",
    "workpiece_confidence",
}
REQUIRED_GT_KEYS = {
    "person_in_hazard_zone",
    "workpiece_present",
    "workpiece_holder",
}
VALID_HUMAN_SIGNALS = {
    "START",
    "NONE",
    "READY",
    "RECEIVED",
    "STOP_REQUEST",
    "RESUME_CONFIRM",
}
CONSTRAINTS_HEADER = [
    "constraint_id",
    "text",
    "classification",
    "source_or_assumption",
    "state_or_transition",
    "scenario_id",
]


def convert_prior_stop_resume(
    prior_csv: Path | None = None,
    out_jsonl: Path | None = None,
) -> Path:
    src = prior_csv or (PROJECT_ROOT / "prior" / "logs" / "stop_resume_log.csv")
    dst = out_jsonl or (PROJECT_ROOT / "logs" / "prior_stop_resume.jsonl")
    if not src.exists():
        raise FileNotFoundError(f"Prior stop/resume log not found: {src}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    with src.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            converted: dict[str, Any] = {}
            for key, value in row.items():
                out_key = "scenario_id" if key == "scenario" else key
                if out_key == "step":
                    converted[out_key] = int(value)
                elif out_key in {"person_distance_m", "person_confidence"}:
                    converted[out_key] = float(value)
                else:
                    converted[out_key] = value
            lines.append(json.dumps(converted, ensure_ascii=False, separators=(",", ":")))

    dst.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return dst


def _deterministic_u(seed: int, scenario_id: str, step: int, field: str) -> float:
    token = f"{seed}:{scenario_id}:{step}:{field}".encode("utf-8")
    digest_hex = hashlib.sha256(token).hexdigest()[:8]
    return int(digest_hex, 16) / (2**32)


def _metric_value(seed: int, scenario_id: str, step: int, field: str, mode: str) -> float:
    u = _deterministic_u(seed, scenario_id, step, field)
    if mode == "safe_dist":
        val = 1.5 + u
    elif mode == "hazard_dist":
        val = 0.2 + 0.6 * u
    elif mode == "normal_conf":
        val = 0.85 + 0.14 * u
    elif mode == "low_conf":
        val = 0.40 + 0.25 * u
    else:
        raise ValueError(f"Unknown metric mode: {mode}")
    return round(val, 6)


def validate_scenario_records(
    records: list[dict[str, Any]],
    scene: dict[str, Any],
) -> None:
    if not isinstance(records, list) or not records:
        raise ValueError("시나리오 파일은 비어 있지 않은 JSON 배열이어야 합니다.")

    valid_holders = {"none", str(scene["person_id"]), str(scene["robot_id"])}
    seen_scenario_ids: set[str] = set()
    first_id = records[0].get("scenario_id")

    for idx, item in enumerate(records):
        if not isinstance(item, dict):
            raise ValueError(f"step {idx}: 항목이 JSON 객체가 아닙니다.")

        keys = set(item.keys())
        missing = REQUIRED_STEP_KEYS - keys
        extra = keys - REQUIRED_STEP_KEYS
        if missing:
            raise ValueError(f"step {idx}: 필수 필드 누락 ({sorted(missing)})")
        if extra:
            raise ValueError(f"step {idx}: 알 수 없는 추가 필드 ({sorted(extra)})")

        sc_id = item["scenario_id"]
        if sc_id != first_id:
            raise ValueError(f"step {idx}: 한 파일 내 scenario_id 불일치 ({sc_id} != {first_id})")

        step_num = item["step"]
        if not isinstance(step_num, int) or isinstance(step_num, bool) or step_num != idx:
            raise ValueError(f"step {idx}: 역순이거나 중복되거나 누락된 step ({step_num})")

        obs = item["observations"]
        if not isinstance(obs, dict):
            raise ValueError(f"step {idx}: observations가 객체가 아닙니다.")
        if REQUIRED_OBS_KEYS - set(obs.keys()):
            raise ValueError(f"step {idx}: observations 필수 필드 누락 ({sorted(REQUIRED_OBS_KEYS - set(obs.keys()))})")
        if set(obs.keys()) - REQUIRED_OBS_KEYS:
            raise ValueError(f"step {idx}: observations 알 수 없는 추가 필드 ({sorted(set(obs.keys()) - REQUIRED_OBS_KEYS)})")

        for conf_key in ("person_confidence", "workpiece_confidence"):
            conf_val = obs[conf_key]
            if not (0.0 <= float(conf_val) <= 1.0):
                raise ValueError(f"step {idx}: {conf_key}가 [0, 1] 범위를 벗어남 ({conf_val})")

        gt = item["ground_truth"]
        if not isinstance(gt, dict):
            raise ValueError(f"step {idx}: ground_truth가 객체가 아닙니다.")
        if REQUIRED_GT_KEYS - set(gt.keys()):
            raise ValueError(f"step {idx}: ground_truth 필수 필드 누락 ({sorted(REQUIRED_GT_KEYS - set(gt.keys()))})")
        if set(gt.keys()) - REQUIRED_GT_KEYS:
            raise ValueError(f"step {idx}: ground_truth 알 수 없는 추가 필드 ({sorted(set(gt.keys()) - REQUIRED_GT_KEYS)})")

        holder = gt["workpiece_holder"]
        if holder not in valid_holders:
            raise ValueError(f"step {idx}: scene ID와 결합되지 않는 workpiece_holder ({holder})")

        if item["human_signal"] not in VALID_HUMAN_SIGNALS:
            raise ValueError(f"step {idx}: 허용되지 않은 human_signal ({item['human_signal']})")

    seen_scenario_ids.add(str(first_id))


def _make_step(
    seed: int,
    scenario_id: str,
    step: int,
    *,
    human_signal: str,
    expected_state: str,
    workpiece_holder: str,
    dist_mode: str = "safe_dist",
    person_conf_mode: str = "normal_conf",
    wp_detected: bool = True,
    wp_conf_mode: str = "normal_conf",
    in_hazard: bool = False,
    wp_present: bool = True,
) -> dict[str, Any]:
    return {
        "scenario_id": scenario_id,
        "step": step,
        "observations": {
            "person_distance_m": _metric_value(seed, scenario_id, step, "person_distance_m", dist_mode),
            "person_confidence": _metric_value(seed, scenario_id, step, "person_confidence", person_conf_mode),
            "workpiece_detected": wp_detected,
            "workpiece_confidence": _metric_value(seed, scenario_id, step, "workpiece_confidence", wp_conf_mode),
        },
        "ground_truth": {
            "person_in_hazard_zone": in_hazard,
            "workpiece_present": wp_present,
            "workpiece_holder": workpiece_holder,
        },
        "human_signal": human_signal,
        "expected_state": expected_state,
    }


def _build_all_scenarios(seed: int) -> dict[str, list[dict[str, Any]]]:
    # N1: 정상 (step 0..4)
    n1 = [
        _make_step(seed, "N1", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(seed, "N1", 1, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "N1", 2, human_signal="READY", expected_state="인계", workpiece_holder="robot"),
        _make_step(seed, "N1", 3, human_signal="RECEIVED", expected_state="인계", workpiece_holder="robot"),
        _make_step(seed, "N1", 4, human_signal="NONE", expected_state="대기", workpiece_holder="person"),
    ]

    # N2: step 1 작업물 신뢰도 저하 -> HOLD 후 step 2 회복 -> 한 단계 늦춰 step 5 대기 도달
    n2 = [
        _make_step(seed, "N2", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(
            seed,
            "N2",
            1,
            human_signal="NONE",
            expected_state="운반",
            workpiece_holder="robot",
            wp_conf_mode="low_conf",
        ),
        _make_step(seed, "N2", 2, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "N2", 3, human_signal="READY", expected_state="인계", workpiece_holder="robot"),
        _make_step(seed, "N2", 4, human_signal="RECEIVED", expected_state="인계", workpiece_holder="robot"),
        _make_step(seed, "N2", 5, human_signal="NONE", expected_state="대기", workpiece_holder="person"),
    ]

    # F1: step 1 위험구역 진입 + 낮은 사람 신뢰도 -> 안전정지 -> 복구확인 -> 운반
    f1 = [
        _make_step(seed, "F1", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(
            seed,
            "F1",
            1,
            human_signal="NONE",
            expected_state="안전정지",
            workpiece_holder="robot",
            dist_mode="hazard_dist",
            person_conf_mode="low_conf",
            in_hazard=True,
        ),
        _make_step(seed, "F1", 2, human_signal="NONE", expected_state="안전정지", workpiece_holder="robot"),
        _make_step(seed, "F1", 3, human_signal="RESUME_CONFIRM", expected_state="복구확인", workpiece_holder="robot"),
        _make_step(seed, "F1", 4, human_signal="NONE", expected_state="운반", workpiece_holder="robot"),
    ]

    # F2: step 2 사람 신호 STOP_REQUEST -> 안전정지 -> 복구확인 -> 인계대기
    f2 = [
        _make_step(seed, "F2", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(seed, "F2", 1, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "F2", 2, human_signal="STOP_REQUEST", expected_state="안전정지", workpiece_holder="robot"),
        _make_step(seed, "F2", 3, human_signal="NONE", expected_state="안전정지", workpiece_holder="robot"),
        _make_step(seed, "F2", 4, human_signal="RESUME_CONFIRM", expected_state="복구확인", workpiece_holder="robot"),
        _make_step(seed, "F2", 5, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
    ]

    # F3: step 2, 3 연속 NONE (두 번째 미확인 주기 시간 초과) -> 안전정지 -> 복구확인 -> 인계대기
    f3 = [
        _make_step(seed, "F3", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(seed, "F3", 1, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "F3", 2, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "F3", 3, human_signal="NONE", expected_state="안전정지", workpiece_holder="robot"),
        _make_step(seed, "F3", 4, human_signal="NONE", expected_state="안전정지", workpiece_holder="robot"),
        _make_step(seed, "F3", 5, human_signal="RESUME_CONFIRM", expected_state="복구확인", workpiece_holder="robot"),
        _make_step(seed, "F3", 6, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
    ]

    # F4: step 3 작업물 존재/감지 false, 낮은 작업물 신뢰도 -> 안전정지 -> 복구확인 -> 대기
    f4 = [
        _make_step(seed, "F4", 0, human_signal="START", expected_state="운반", workpiece_holder="none"),
        _make_step(seed, "F4", 1, human_signal="NONE", expected_state="인계대기", workpiece_holder="robot"),
        _make_step(seed, "F4", 2, human_signal="READY", expected_state="인계", workpiece_holder="robot"),
        _make_step(
            seed,
            "F4",
            3,
            human_signal="RECEIVED",
            expected_state="안전정지",
            workpiece_holder="none",
            wp_detected=False,
            wp_conf_mode="low_conf",
            wp_present=False,
        ),
        _make_step(seed, "F4", 4, human_signal="NONE", expected_state="안전정지", workpiece_holder="none"),
        _make_step(seed, "F4", 5, human_signal="RESUME_CONFIRM", expected_state="복구확인", workpiece_holder="none"),
        _make_step(seed, "F4", 6, human_signal="NONE", expected_state="대기", workpiece_holder="none"),
    ]

    return {"N1": n1, "N2": n2, "F1": f1, "F2": f2, "F3": f3, "F4": f4}


def generate_scenarios(seed: int = 20260811, out_dir: Path | None = None) -> Path:
    root = PROJECT_ROOT
    target_dir = out_dir or (root / "scenarios")
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. scene.json 생성
    scene = {
        "person_id": "person",
        "robot_id": "robot",
        "task_id": "part_handoff",
        "handoff_zone": "handoff_zone",
        "hazard_distance_m": 1.0,
    }
    scene_path = root / "scene.json"
    scene_path.write_text(
        json.dumps(scene, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # 2. 시나리오 6개(N1, N2, F1, F2, F3, F4) 생성 및 검증
    all_scenarios = _build_all_scenarios(seed=seed)
    seen_ids: set[str] = set()
    for sc_id, records in all_scenarios.items():
        if sc_id in seen_ids:
            raise ValueError(f"중복 scenario_id: {sc_id}")
        seen_ids.add(sc_id)
        validate_scenario_records(records, scene)

        file_path = target_dir / f"{sc_id}.json"
        serialized = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        file_path.write_text(serialized, encoding="utf-8")

    # 3. constraints.csv (없을 때만 헤더 생성, 이미 있으면 덮어쓰지 않음)
    constraints_path = root / "constraints.csv"
    if not constraints_path.exists():
        constraints_path.write_text(",".join(CONSTRAINTS_HEADER) + "\n", encoding="utf-8")

    # 4. prior 로그 변환 (logs/prior_stop_resume.jsonl)
    convert_prior_stop_resume()
   



def _load_controller_class(controller_name: str):
    if controller_name == "controller":
        return HandoffController
    if controller_name == "controller_v0":
        from . import controller_v0

        return controller_v0.HandoffController
    raise ValueError(f"Unknown controller: {controller_name}")


def run_scenario(
    scenario_path: str | Path,
    log_dir: Path | None = None,
    *,
    person_threshold: float | None = None,
    controller_name: str = "controller",
    dry_run: bool = False,
) -> dict[str, Any]:
    src = Path(scenario_path)
    if not src.is_absolute():
        src = PROJECT_ROOT / src
    if not src.exists():
        raise FileNotFoundError(f"Scenario file not found: {src}")

    scene_file = PROJECT_ROOT / "scene.json"
    scene = json.loads(scene_file.read_text(encoding="utf-8")) if scene_file.exists() else {
        "person_id": "person",
        "robot_id": "robot",
        "hazard_distance_m": 1.0,
    }

    records = json.loads(src.read_text(encoding="utf-8"))
    validate_scenario_records(records, scene)

    cfg = SafetyConfig()
    if person_threshold is not None:
        cfg.person_confidence_min = float(person_threshold)

    ctrl_cls = _load_controller_class(controller_name)
    ctrl = ctrl_cls(config=cfg)

    step_outputs: list[dict[str, Any]] = []
    jsonl_lines: list[str] = []
    cli_lines: list[str] = []

    for rec in records:
        res = ctrl.step(rec["observations"], rec["human_signal"])
        out_row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "scenario_id": rec["scenario_id"],
            "step": rec["step"],
            "previous_state": res.previous_state,
            "event": res.event,
            "condition_result": res.condition_result,
            "command": res.command,
            "reason_code": res.reason_code,
            "next_state": res.next_state,
            "allowed_speed_ratio": res.allowed_speed_ratio,
        }
        step_outputs.append(out_row)
        jsonl_lines.append(json.dumps(out_row, ensure_ascii=False, separators=(",", ":")))

    summary = evaluate_scenario(records, step_outputs, stop_distance_m=cfg.stop_distance_m)
    step_viol_map = {sr.step: len(sr.violations) > 0 for sr in summary.step_results}

    for rec, out_row in zip(records, step_outputs):
        v_flag = "true" if step_viol_map.get(int(rec["step"]), False) else "false"
        cli_lines.append(
            f"{rec['scenario_id']} step {rec['step']} signal={rec['human_signal']} "
            f"command={out_row['command']} next_state={out_row['next_state']} violation={v_flag}"
        )

    log_file: Path | None = None
    if not dry_run and log_dir is not None:
        out_dir = Path(log_dir)
        if not out_dir.is_absolute():
            out_dir = PROJECT_ROOT / out_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        sc_id = str(records[0]["scenario_id"])
        log_file = out_dir / f"{sc_id}.jsonl"
        log_file.write_text("\n".join(jsonl_lines) + ("\n" if jsonl_lines else ""), encoding="utf-8")

    return {
        "cli_lines": cli_lines,
        "summary": summary,
        "log_file": log_file,
    }
   
   
   
    return target_dir