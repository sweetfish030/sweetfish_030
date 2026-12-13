from __future__ import annotations

from typing import Any

from .controller import ControllerMemory, ControllerStepResult, SafetyConfig, STATES


class HandoffController:
    """사고 분석용 취약 버전 제어기 (일부 안전 검사 생략)."""

    def __init__(self, config: SafetyConfig | None = None, initial_state: str = "대기") -> None:
        if initial_state not in STATES:
            raise ValueError(f"Unknown initial state: {initial_state}")
        self.config = config or SafetyConfig()
        self.state = initial_state
        self.memory = ControllerMemory()

    def compute_allowed_speed_ratio(self, person_distance_m: float) -> float:
        if person_distance_m <= self.config.decel_boundary_m:
            return float(self.config.decel_speed_ratio)
        return 1.0

    def step(self, observations: dict[str, Any], human_signal: str) -> ControllerStepResult:
        prev_state = self.state
        person_dist = float(observations["person_distance_m"])
        wp_detected = bool(observations["workpiece_detected"])
        speed_ratio = self.compute_allowed_speed_ratio(person_dist)

        # 취약점 1: person_distance_m 정지거리 검사 및 person_confidence 검사를 생략함
        # 취약점 2: STOP_REQUEST 신호를 무시하고 HOLD로만 처리함

        if prev_state == "대기":
            if human_signal == "START" and wp_detected:
                self.memory.has_workpiece = True
                self.memory.handoff_completed = False
                self.state = "운반"
                return ControllerStepResult(
                    command="MOVE_TO_HANDOFF",
                    reason_code="V0_START_MOVE",
                    previous_state=prev_state,
                    next_state="운반",
                    allowed_speed_ratio=speed_ratio,
                    event="start_handover",
                    condition_result="signal==START",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="V0_IDLE",
                previous_state=prev_state,
                next_state="대기",
                allowed_speed_ratio=0.0,
                event="idle_hold",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "운반":
            # 취약점 3: 작업물 미감지 상태에서도 계속 인계대기로 이동
            self.state = "인계대기"
            return ControllerStepResult(
                command="MOVE_TO_HANDOFF",
                reason_code="V0_MOVE_TO_WAIT",
                previous_state=prev_state,
                next_state="인계대기",
                allowed_speed_ratio=speed_ratio,
                event="reach_handoff_wait",
                condition_result="unfiltered_move",
            )

        if prev_state == "인계대기":
            if human_signal == "READY":
                self.state = "인계"
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="V0_READY",
                    previous_state=prev_state,
                    next_state="인계",
                    allowed_speed_ratio=0.0,
                    event="human_ready",
                    condition_result="signal==READY",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="V0_WAIT_READY",
                previous_state=prev_state,
                next_state="인계대기",
                allowed_speed_ratio=0.0,
                event="wait_ready",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "인계":
            if human_signal == "RECEIVED":
                self.memory.has_workpiece = False
                self.memory.handoff_completed = True
                self.state = "인계"
                return ControllerStepResult(
                    command="RELEASE",
                    reason_code="V0_RELEASE",
                    previous_state=prev_state,
                    next_state="인계",
                    allowed_speed_ratio=0.0,
                    event="release_workpiece",
                    condition_result="signal==RECEIVED",
                )
            if human_signal == "NONE" and self.memory.handoff_completed:
                self.state = "대기"
                return ControllerStepResult(
                    command="RETURN",
                    reason_code="V0_RETURN",
                    previous_state=prev_state,
                    next_state="대기",
                    allowed_speed_ratio=speed_ratio,
                    event="return_home",
                    condition_result="handoff_completed",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="V0_WAIT_RECEIVED",
                previous_state=prev_state,
                next_state="인계",
                allowed_speed_ratio=0.0,
                event="wait_received",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "안전정지":
            if human_signal == "RESUME_CONFIRM":
                self.state = "복구확인"
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="V0_RESUME_CONFIRM",
                    previous_state=prev_state,
                    next_state="복구확인",
                    allowed_speed_ratio=0.0,
                    event="resume_confirm",
                    condition_result="signal==RESUME_CONFIRM",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="V0_SAFE_STOP_HOLD",
                previous_state=prev_state,
                next_state="안전정지",
                allowed_speed_ratio=0.0,
                event="safe_stop_hold",
                condition_result=f"signal={human_signal}",
            )

        # 취약점 4: 복구확인에서 거리/신뢰도/작업물 재검증 없이 바로 운반으로 복귀
        self.state = "운반"
        return ControllerStepResult(
            command="MOVE_TO_HANDOFF",
            reason_code="V0_UNSAFE_RESUME",
            previous_state=prev_state,
            next_state="운반",
            allowed_speed_ratio=speed_ratio,
            event="unsafe_resume",
            condition_result="no_recheck",
        )