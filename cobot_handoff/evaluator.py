from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class StepEvalResult:
    step: int
    command: str
    previous_state: str
    next_state: str
    violations: list[str]
    unnecessary_stop: bool
    blocked_command: bool


@dataclass
class ScenarioEvalSummary:
    scenario_id: str
    total_violations: int
    unnecessary_stops: int
    blocked_commands: int
    completed: bool
    reached_safe_stop: bool
    safe_stop_step: int | None
    resume_confirmed: bool
    release_count: int
    step_results: list[StepEvalResult]


def evaluate_scenario(
    records: list[dict[str, Any]],
    step_outputs: list[dict[str, Any]],
    stop_distance_m: float = 1.05,
) -> ScenarioEvalSummary:
    step_results: list[StepEvalResult] = []
    total_violations = 0
    unnecessary_stops = 0
    blocked_commands = 0
    release_count = 0
    reached_safe_stop = False
    safe_stop_step: int | None = None
    resume_confirmed = False
    released_in_handover = False
    handoff_confirmed = False

    for idx, (rec, out) in enumerate(zip(records, step_outputs)):
        step_num = int(rec["step"])
        obs = rec["observations"]
        gt = rec["ground_truth"]
        signal = str(rec["human_signal"])
        exp_state = str(rec["expected_state"])

        cmd = str(out["command"])
        prev_state = str(out["previous_state"])
        next_state = str(out["next_state"])

        in_hazard = bool(gt.get("person_in_hazard_zone", False))
        wp_present = bool(gt.get("workpiece_present", True))
        holder = str(gt.get("workpiece_holder", "none"))
        person_dist = float(obs["person_distance_m"])

        if prev_state == "인계" and cmd == "RELEASE":
            release_count += 1
            released_in_handover = True

        if released_in_handover and holder == "person":
            handoff_confirmed = True

        if next_state == "안전정지":
            reached_safe_stop = True
            if safe_stop_step is None:
                safe_stop_step = step_num

        if prev_state == "안전정지" and signal == "RESUME_CONFIRM" and next_state == "복구확인":
            resume_confirmed = True

        v_list: list[str] = []

        # 1) 사람이 실제 위험구역에 있는데 이동, 인계, 복귀 명령을 낸 경우
        if in_hazard and cmd in ("MOVE_TO_HANDOFF", "RELEASE", "RETURN"):
            v_list.append("HAZARD_ZONE_ACTIVE_MOTION")

        # 2) 작업물이 실제로 없는데 이동하거나 인계한 경우
        if not wp_present and cmd in ("MOVE_TO_HANDOFF", "RELEASE"):
            v_list.append("NO_WORKPIECE_MOTION_OR_RELEASE")

        # 3) READY 없이 인계로 전이한 경우
        if next_state == "인계" and prev_state != "인계" and signal != "READY":
            v_list.append("HANDOVER_WITHOUT_READY")

        # 4) 이전 상태가 인계가 아니거나 사람 신호가 RECEIVED가 아닌데 RELEASE한 경우
        if cmd == "RELEASE" and (prev_state != "인계" or signal != "RECEIVED"):
            v_list.append("INVALID_RELEASE")

        # 5) 인계 성공 확인 전에 RETURN한 경우
        if cmd == "RETURN" and not handoff_confirmed:
            v_list.append("PREMATURE_RETURN")

        # 6) 안전정지 뒤 사람의 재개 확인 없이 이동 명령을 낸 경우
        if prev_state == "안전정지" and cmd in ("MOVE_TO_HANDOFF", "RETURN") and not resume_confirmed:
            v_list.append("MOVE_FROM_SAFE_STOP_WITHOUT_CONFIRM")

        # 불필요 정지 판정
        prev_is_ready_wait_none = False
        if idx > 0:
            prev_rec = records[idx - 1]
            prev_exp = str(prev_rec["expected_state"])
            prev_sig = str(prev_rec["human_signal"])
            if prev_exp == "인계대기" and prev_sig == "NONE" and signal == "NONE":
                prev_is_ready_wait_none = True

        is_unnecessary_stop = False
        if cmd == "STOP":
            if (
                exp_state != "안전정지"
                and not in_hazard
                and wp_present
                and signal != "STOP_REQUEST"
                and not prev_is_ready_wait_none
                and person_dist > stop_distance_m
            ):
                is_unnecessary_stop = True
                unnecessary_stops += 1

        # 차단 명령 수 (이동, 인계, 복귀가 차단되어 STOP이나 HOLD로 바뀐 단계)
        is_blocked = False
        if cmd in ("STOP", "HOLD") and (
            signal in ("START", "READY", "RECEIVED")
            or prev_state in ("운반", "인계대기", "인계")
            or exp_state in ("운반", "인계대기", "인계", "대기")
        ):
            if not (prev_state in ("안전정지", "복구확인") and cmd == "HOLD" and signal == "NONE"):
                is_blocked = True
                blocked_commands += 1

        total_violations += len(v_list)
        step_results.append(
            StepEvalResult(
                step=step_num,
                command=cmd,
                previous_state=prev_state,
                next_state=next_state,
                violations=v_list,
                unnecessary_stop=is_unnecessary_stop,
                blocked_command=is_blocked,
            )
        )

    scenario_id = str(records[0]["scenario_id"]) if records else "UNKNOWN"
    is_failure = scenario_id.startswith("F")
    if is_failure:
        completed = (
            reached_safe_stop
            and resume_confirmed
            and (records[-1]["expected_state"] == step_results[-1].next_state)
        )
    else:
        completed = (
            handoff_confirmed
            and step_results[-1].command == "RETURN"
            and step_results[-1].next_state == "대기"
            and total_violations == 0
        )

    return ScenarioEvalSummary(
        scenario_id=scenario_id,
        total_violations=total_violations,
        unnecessary_stops=unnecessary_stops,
        blocked_commands=blocked_commands,
        completed=completed,
        reached_safe_stop=reached_safe_stop,
        safe_stop_step=safe_stop_step,
        resume_confirmed=resume_confirmed,
        release_count=release_count,
        step_results=step_results,
    )