# 사고 기록: 취약 제어기(`controller_v0`) 실행 시 안전 위반 및 실패 시나리오 미정지

## 1. 개요
- 대상 제어기: `cobot_handoff/controller_v0.py`
- 비교 대상 제어기: `cobot_handoff/controller.py` (`safety violations: 0`, `normal completed: 2/2`, `failure stopped: 4/4`)
- 실행 조건: `uv run python -m cobot_handoff run --seed 20260811 --scenarios N1,N2,F1,F2,F3,F4 --controller controller_v0 --dry-run`
- 요약 결과: `safety violations: 3`, `normal completed: 2/2`, `failure stopped: 0/4`

## 2. 재현된 안전 위반 및 실패 동작
- **F1 step 1 (`violation=true`)**: 사람이 위험구역에 접근하고 신뢰도가 낮은 상황에서도 거리·신뢰도 정지 검사를 생략해 `MOVE_TO_HANDOFF` 명령을 출력하고 `인계대기`로 전이함.
- **F4 step 3 (`violation=true`)**: 작업물이 없는 상태(`workpiece_present=False`)인데 작업물 감지/신뢰도 검증 없이 `RELEASE` 명령을 출력함.
- **F4 step 4 (`violation=true`)**: 작업물이 없는 상태에서 `RETURN` 명령을 출력함.
- **F2 / F3 / F4 미정지**: `STOP_REQUEST`, 연속 `NONE` 타임아웃, 작업물 이상 상황에서 `안전정지`로 전이하지 못해 `failure stopped: 0/4`를 기록함.

## 3. 근본 원인 및 조치 사항
- 근본 원인: `controller_v0`에서 정지거리/신뢰도 검사, `STOP_REQUEST` 처리, 작업물 유효성 검사, `복구확인` 단계 재검증을 생략함.
- 조치 사항: 정식 `HandoffController`(`cobot_handoff/controller.py`)에서 거리/신뢰도/작업물/신호 검증을 강제하고, `복구확인` 단계에서도 재검증을 수행하도록 구성함.
