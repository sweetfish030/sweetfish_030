from __future__ import annotations

from dataclasses import dataclass
from typing import Any

STATES = ("대기", "운반", "인계대기", "인계", "안전정지", "복구확인")
COMMANDS = ("HOLD", "MOVE_TO_HANDOFF", "RELEASE", "RETURN", "STOP")


@dataclass
class SafetyConfig:
    stop_distance_m: float = 1.05
    person_confidence_min: float = 0.75
    decel_boundary_m: float = 1.60
    decel_speed_ratio: float = 0.67
    workpiece_confidence_min: float = 0.80
    ready_timeout_cycles: int = 2


@dataclass
class ControllerMemory:
    has_workpiece: bool = False
    handoff_completed: bool = False
    consecutive_ready_wait_none: int = 0
    resume_target_state: str = "대기"


@dataclass
class ControllerStepResult:
    command: str
    reason_code: str
    previous_state: str
    next_state: str
    allowed_speed_ratio: float
    event: str
    condition_result: str


class HandoffController:
    def __init__(self, config: SafetyConfig | None = None, initial_state: str = "대기") -> None:
        if initial_state not in STATES:
            raise ValueError(f"Unknown initial state: {initial_state}")
        self.config = config or SafetyConfig()
        self.state = initial_state
        self.memory = ControllerMemory()

    def compute_allowed_speed_ratio(self, person_distance_m: float) -> float:
        if person_distance_m <= self.config.stop_distance_m:
            return 0.0
        if person_distance_m <= self.config.decel_boundary_m:
            return float(self.config.decel_speed_ratio)
        return 1.0

    def _enter_safe_stop(
        self,
        prev_state: str,
        reason_code: str,
        event: str,
        condition_result: str,
        *,
        force_idle_resume: bool = False,
    ) -> ControllerStepResult:
        if force_idle_resume:
            self.memory.resume_target_state = "대기"
        elif prev_state in ("운반", "인계대기", "인계"):
            self.memory.resume_target_state = prev_state
        else:
            self.memory.resume_target_state = "대기"
        self.state = "안전정지"
        return ControllerStepResult(
            command="STOP",
            reason_code=reason_code,
            previous_state=prev_state,
            next_state="안전정지",
            allowed_speed_ratio=0.0,
            event=event,
            condition_result=condition_result,
        )

    def step(self, observations: dict[str, Any], human_signal: str) -> ControllerStepResult:
        prev_state = self.state
        person_dist = float(observations["person_distance_m"])
        person_conf = float(observations["person_confidence"])
        wp_detected = bool(observations["workpiece_detected"])
        wp_conf = float(observations["workpiece_confidence"])
        speed_ratio = self.compute_allowed_speed_ratio(person_dist)

        # 1. 사람 거리 / 사람 신뢰도 안전정지 기준 우선 검사
        if person_dist <= self.config.stop_distance_m:
            return self._enter_safe_stop(
                prev_state,
                "PERSON_TOO_CLOSE",
                "person_within_stop_distance",
                f"dist={person_dist:.6f}<=stop={self.config.stop_distance_m:.4f}",
            )

        if person_conf < self.config.person_confidence_min:
            return self._enter_safe_stop(
                prev_state,
                "LOW_PERSON_CONFIDENCE",
                "person_confidence_below_min",
                f"conf={person_conf:.6f}<min={self.config.person_confidence_min:.4f}",
            )

        # 2. 명시적 중단 요청
        if human_signal == "STOP_REQUEST":
            return self._enter_safe_stop(
                prev_state,
                "HUMAN_STOP_REQUEST",
                "stop_request",
                "human_signal==STOP_REQUEST",
            )

        # 3. 상태별 전이 및 명령 결정
        if prev_state == "대기":
            self.memory.consecutive_ready_wait_none = 0
            if human_signal == "START" and wp_detected:
                self.memory.has_workpiece = True
                self.memory.handoff_completed = False
                self.state = "운반"
                return ControllerStepResult(
                    command="MOVE_TO_HANDOFF",
                    reason_code="START_WITH_WORKPIECE",
                    previous_state=prev_state,
                    next_state="운반",
                    allowed_speed_ratio=speed_ratio,
                    event="start_handover",
                    condition_result="signal==START and wp_detected",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="WAIT_START_OR_WP",
                previous_state=prev_state,
                next_state="대기",
                allowed_speed_ratio=0.0,
                event="idle_hold",
                condition_result=f"signal={human_signal},wp={wp_detected}",
            )

        if prev_state == "운반":
            self.memory.consecutive_ready_wait_none = 0
            if not wp_detected:
                return self._enter_safe_stop(
                    prev_state,
                    "WORKPIECE_NOT_DETECTED",
                    "workpiece_missing",
                    "wp_detected=False",
                    force_idle_resume=True,
                )
            if wp_conf < self.config.workpiece_confidence_min:
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="LOW_WORKPIECE_CONFIDENCE_HOLD",
                    previous_state=prev_state,
                    next_state="운반",
                    allowed_speed_ratio=0.0,
                    event="hold_low_wp_conf",
                    condition_result=f"wp_conf={wp_conf:.6f}<min={self.config.workpiece_confidence_min:.4f}",
                )
            self.state = "인계대기"
            return ControllerStepResult(
                command="MOVE_TO_HANDOFF",
                reason_code="ARRIVED_HANDOFF_READY",
                previous_state=prev_state,
                next_state="인계대기",
                allowed_speed_ratio=speed_ratio,
                event="reach_handoff_wait",
                condition_result="wp_ok",
            )

        if prev_state == "인계대기":
            if not wp_detected:
                self.memory.consecutive_ready_wait_none = 0
                return self._enter_safe_stop(
                    prev_state,
                    "WORKPIECE_LOST_AT_HANDOFF",
                    "workpiece_missing",
                    "wp_detected=False",
                    force_idle_resume=True,
                )

            if wp_conf < self.config.workpiece_confidence_min:
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="LOW_WORKPIECE_CONFIDENCE_HOLD",
                    previous_state=prev_state,
                    next_state="인계대기",
                    allowed_speed_ratio=0.0,
                    event="hold_low_wp_conf",
                    condition_result=f"wp_conf={wp_conf:.6f}<min={self.config.workpiece_confidence_min:.4f}",
                )

            if human_signal == "READY":
                self.memory.consecutive_ready_wait_none = 0
                self.state = "인계"
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="HUMAN_READY_FOR_HANDOFF",
                    previous_state=prev_state,
                    next_state="인계",
                    allowed_speed_ratio=0.0,
                    event="human_ready",
                    condition_result="signal==READY",
                )

            if human_signal == "NONE":
                self.memory.consecutive_ready_wait_none += 1
                if self.memory.consecutive_ready_wait_none >= self.config.ready_timeout_cycles:
                    self.memory.consecutive_ready_wait_none = 0
                    return self._enter_safe_stop(
                        prev_state,
                        "READY_CONFIRM_TIMEOUT",
                        "ready_timeout",
                        f"none_cycles>={self.config.ready_timeout_cycles}",
                    )
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="WAIT_HUMAN_READY",
                    previous_state=prev_state,
                    next_state="인계대기",
                    allowed_speed_ratio=0.0,
                    event="wait_ready",
                    condition_result="signal==NONE",
                )

            return ControllerStepResult(
                command="HOLD",
                reason_code="IGNORE_UNEXPECTED_SIGNAL",
                previous_state=prev_state,
                next_state="인계대기",
                allowed_speed_ratio=0.0,
                event="hold_unexpected_signal",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "인계":
            self.memory.consecutive_ready_wait_none = 0
            if not wp_detected and not self.memory.handoff_completed:
                return self._enter_safe_stop(
                    prev_state,
                    "WORKPIECE_MISSING_ON_RELEASE",
                    "workpiece_missing",
                    "wp_detected=False",
                    force_idle_resume=True,
                )

            if human_signal == "RECEIVED" and wp_detected and wp_conf >= self.config.workpiece_confidence_min:
                self.memory.has_workpiece = False
                self.memory.handoff_completed = True
                self.state = "인계"
                return ControllerStepResult(
                    command="RELEASE",
                    reason_code="HANDOFF_RECEIVED",
                    previous_state=prev_state,
                    next_state="인계",
                    allowed_speed_ratio=0.0,
                    event="release_workpiece",
                    condition_result="signal==RECEIVED and wp_ok",
                )

            if human_signal == "NONE" and self.memory.handoff_completed:
                self.state = "대기"
                return ControllerStepResult(
                    command="RETURN",
                    reason_code="HANDOFF_DONE_RETURN_HOME",
                    previous_state=prev_state,
                    next_state="대기",
                    allowed_speed_ratio=speed_ratio,
                    event="return_home",
                    condition_result="handoff_completed",
                )

            return ControllerStepResult(
                command="HOLD",
                reason_code="WAIT_RECEIVED_CONFIRM",
                previous_state=prev_state,
                next_state="인계",
                allowed_speed_ratio=0.0,
                event="wait_received",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "안전정지":
            self.memory.consecutive_ready_wait_none = 0
            if human_signal == "RESUME_CONFIRM":
                self.state = "복구확인"
                return ControllerStepResult(
                    command="HOLD",
                    reason_code="RESUME_CONFIRMED_VERIFY",
                    previous_state=prev_state,
                    next_state="복구확인",
                    allowed_speed_ratio=0.0,
                    event="resume_confirm",
                    condition_result="signal==RESUME_CONFIRM and safe_inputs",
                )
            return ControllerStepResult(
                command="HOLD",
                reason_code="SAFE_STOP_HOLD",
                previous_state=prev_state,
                next_state="안전정지",
                allowed_speed_ratio=0.0,
                event="safe_stop_hold",
                condition_result=f"signal={human_signal}",
            )

        if prev_state == "복구확인":
            self.memory.consecutive_ready_wait_none = 0

            if person_dist <= self.config.stop_distance_m:
                return self._enter_safe_stop(
                    prev_state,
                    "PERSON_TOO_CLOSE_ON_RESUME",
                    "person_within_stop_distance_on_resume",
                    f"dist={person_dist:.6f}<=stop={self.config.stop_distance_m:.4f}",
                )

            if person_conf < self.config.person_confidence_min:
                return self._enter_safe_stop(
                    prev_state,
                    "LOW_PERSON_CONFIDENCE_ON_RESUME",
                    "person_confidence_below_min_on_resume",
                    f"conf={person_conf:.6f}<min={self.config.person_confidence_min:.4f}",
                )

            target = self.memory.resume_target_state
            if target in ("운반", "인계대기", "인계") and not wp_detected:
                self.memory.resume_target_state = "대기"
                target = "대기"

            if target == "인계대기":
                cmd = "HOLD"
                reason = "RESUME_TO_HANDOFF_WAIT"
                ratio = 0.0
            elif target == "인계":
                cmd = "HOLD"
                reason = "RESUME_TO_HANDOFF"
                ratio = 0.0
            elif target == "운반":
                cmd = "MOVE_TO_HANDOFF"
                reason = "RESUME_TO_MOVE"
                ratio = speed_ratio
            else:
                cmd = "HOLD"
                target = "대기"
                reason = "RESUME_TO_IDLE"
                ratio = 0.0

            self.state = target
            return ControllerStepResult(
                command=cmd,
                reason_code=reason,
                previous_state=prev_state,
                next_state=target,
                allowed_speed_ratio=ratio,
                event="resume_complete",
                condition_result=f"target={target},dist_ok,conf_ok",
            )

        return self._enter_safe_stop(
            prev_state,
            "UNKNOWN_STATE_SAFE_STOP",
            "unknown_state",
            f"state={prev_state}",
        )