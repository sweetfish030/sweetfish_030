# 안전 제약 변경 이력 (`constraints_changelog.md`)

## 1. 적용 기준 및 성격
- 본 프로젝트의 안전 제약은 **비인증 안전 시뮬레이션 모델링** 기준이며, 협동로봇 안전 개념(`ISO/TS 15066` SSM/PFL 사고 방식)을 참고하되 파라미터는 시뮬레이션 가정치 및 코드 기준값을 따릅니다.

## 2. 제약 항목 확정 및 변경 이력

| 일자 (KST) | 제약 ID | 변경 유형 | 내용 요약 | 근거 / 출처 |
| --- | --- | --- | --- | --- |
| 2026-12-13 | C-01 | 신규 확정 | 정지 거리 임계값 `1.05 m` 이하 시 `STOP` 및 `안전정지` 전이, 속도 비율 `0.0` 적용 | `controller.py` (`stop_distance_m=1.05`), `evaluator.py` |
| 2026-12-13 | C-02 | 신규 확정 | 사람 감지 신뢰도 최소 기준 `0.75` 미만 시 안전정지 전이 적용 | `controller.py` (`person_confidence_min=0.75`) |
| 2026-12-13 | C-03 | 신규 확정 | 감속 경계 `1.60 m` 이하 구간에서 허용 속도 비율 `0.67` 적용 | `controller.py` (`decel_boundary_m=1.60`, `decel_speed_ratio=0.67`) |
| 2026-12-13 | C-04 | 신규 확정 | `STOP_REQUEST` 수신 시 즉시 `STOP` 및 `안전정지` 진입 의무화 | `controller.py` 상태 전이 규칙 (`L2` 결함 분석 반영) |
| 2026-12-13 | C-05 | 신규 확정 | 작업물 미감지 또는 신뢰도 `0.80` 미만 시 `RELEASE`/`RETURN` 차단 | `controller.py` (`workpiece_confidence_min=0.80`, `L3` 결함 분석 반영) |
| 2026-12-13 | C-06 | 신규 확정 | 인계대기 `NONE` 연속 `2`사이클 타임아웃 시 복귀/대기 전이 규칙 반영 | `controller.py` (`ready_timeout_cycles=2`) |
