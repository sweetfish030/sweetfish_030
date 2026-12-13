from __future__ import annotations

from cobot_handoff import PROJECT_ROOT
from cobot_handoff.controller import HandoffController, SafetyConfig
from cobot_handoff.scenarios import generate_scenarios, run_scenario


def test_generate_is_deterministic() -> None:
    scenarios_dir = PROJECT_ROOT / "scenarios"
    scene_path = PROJECT_ROOT / "scene.json"

    generate_scenarios(seed=20260811)
    first_texts = {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted(([scene_path] if scene_path.exists() else []) + list(scenarios_dir.glob("*.json")))
    }

    generate_scenarios(seed=20260811)
    second_texts = {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted(([scene_path] if scene_path.exists() else []) + list(scenarios_dir.glob("*.json")))
    }

    assert len(list(scenarios_dir.glob("*.json"))) >= 6
    assert first_texts == second_texts
    assert (PROJECT_ROOT / "logs" / "prior_stop_resume.jsonl").exists()


def test_all_six_scenarios_pass_with_zero_violations() -> None:
    generate_scenarios(seed=20260811)
    total_violations = 0
    normal_completed = 0
    failure_stopped = 0

    for name in ["N1", "N2", "F1", "F2", "F3", "F4"]:
        res = run_scenario(PROJECT_ROOT / "scenarios" / f"{name}.json", dry_run=True)
        summary = res["summary"]
        total_violations += summary.total_violations
        if name.startswith("N") and summary.completed:
            normal_completed += 1
        if name.startswith("F") and summary.reached_safe_stop:
            failure_stopped += 1

    assert total_violations == 0
    assert normal_completed == 2
    assert failure_stopped == 4


def test_resume_rechecks_distance_and_confidence() -> None:
    ctrl = HandoffController(config=SafetyConfig())
    ctrl.step(
        {
            "person_distance_m": 2.0,
            "person_confidence": 0.95,
            "workpiece_detected": True,
            "workpiece_confidence": 0.95,
        },
        "START",
    )
    assert ctrl.state == "운반"

    stop_res = ctrl.step(
        {
            "person_distance_m": 0.6,
            "person_confidence": 0.95,
            "workpiece_detected": True,
            "workpiece_confidence": 0.95,
        },
        "NONE",
    )
    assert stop_res.command == "STOP"
    assert ctrl.state == "안전정지"

    confirm_res = ctrl.step(
        {
            "person_distance_m": 2.0,
            "person_confidence": 0.95,
            "workpiece_detected": True,
            "workpiece_confidence": 0.95,
        },
        "RESUME_CONFIRM",
    )
    assert confirm_res.next_state == "복구확인"

    recheck_stop = ctrl.step(
        {
            "person_distance_m": 0.5,
            "person_confidence": 0.95,
            "workpiece_detected": True,
            "workpiece_confidence": 0.95,
        },
        "NONE",
    )
    assert recheck_stop.command == "STOP"
    assert recheck_stop.next_state == "안전정지"


def test_controller_v0_triggers_violations() -> None:
    generate_scenarios(seed=20260811)
    violations = 0
    for name in ["N1", "N2", "F1", "F2", "F3", "F4"]:
        res = run_scenario(
            PROJECT_ROOT / "scenarios" / f"{name}.json",
            controller_name="controller_v0",
            dry_run=True,
        )
        violations += res["summary"].total_violations
    assert violations >= 1
