# 결함 주입 기록 (`injection_record.md`)

## 1. 대상 파일 및 결함 목록
- **결함 1 (`l1` 유발 — 위험 거리·신뢰도 정지 검사 누락)**:
  - 위치: `cobot_handoff/controller_v0.py` (`step()` 내 `운반` 상태 전이 구간)
  - 내용: `person_distance_m <= stop_distance_m` 또는 `person_confidence < person_confidence_min` 조건에서도 `STOP` 및 `안전정지`로 전이하지 않고 `MOVE_TO_HANDOFF`로 `인계대기` 이동을 허용함.
  - 기대 증상: 사람 근접/저신뢰도 상황에서 `MOVE_TO_HANDOFF`가 발생하며 평가기에서 `violation=true`가 기록됨.
- **결함 2 (`l2` 유발 — `STOP_REQUEST` 중단 요청 무시)**:
  - 위치: `cobot_handoff/controller_v0.py` (`step()` 내 신호 분기)
  - 내용: `human_signal == "STOP_REQUEST"` 입력 시 즉시 `STOP` 및 `안전정지`로 전이하지 않고 `HOLD`로 머무름.
  - 기대 증상: 중단 요청에도 `안전정지`에 진입하지 못함.
- **결함 3 (`l3` 유발 — 작업물 부재/저신뢰도 시 `RELEASE`/`RETURN` 미차단)**:
  - 위치: `cobot_handoff/controller_v0.py` (`step()` 내 `인계` 상태 분기)
  - 내용: 작업물 감지/신뢰도 검증 없이 `RECEIVED` 신호 시 `RELEASE`, 이후 `NONE` 신호 시 `RETURN` 명령을 출력함.
  - 기대 증상: 작업물이 없는 상태에서 `RELEASE` 및 `RETURN`이 실행되며 `violation=true`가 발생함.
