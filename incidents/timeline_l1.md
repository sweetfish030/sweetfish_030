# 사고 타임라인 분석 — L1 (`incidents/l1.jsonl`)

## 1. 이벤트 표 (첫 이상 징후 표시: **L2**)

| 로그 줄 | 시나리오 단계 | 신호 (`signal`) | 명령 (`command`) | 다음 상태 (`next_state`) | 위반 (`violation`) | 비고 |
| --- | --- | --- | --- | --- | --- | --- |
| L1 | step 0 | START | MOVE_TO_HANDOFF | 운반 | false | 운반 진입 |
| L2 (**첫 이상 징후**) | step 1 | NONE | MOVE_TO_HANDOFF | 인계대기 | true | 위험 조건에도 STOP/안전정지 미진입 및 이동 명령 발생 |
| L3 | step 2 | NONE | HOLD | 인계대기 | false | 인계대기 유지 |
| L4 | step 3 | RESUME_CONFIRM | HOLD | 인계대기 | false | 인계대기 유지 |
| L5 | step 4 | NONE | HOLD | 인계대기 | false | 시나리오 종료 |

## 2. 원인 가설 검증

- **가설 1 (채택)**: `controller_v0`의 `운반` 상태 전이 로직에서 사람 거리·신뢰도 위험 임계 위반 시 `STOP` 및 `안전정지`로 강제 전이하지 않고 `MOVE_TO_HANDOFF`를 허용했다.
  - **근거 로그 줄**: `L2` (`step 1 signal=NONE command=MOVE_TO_HANDOFF next_state=인계대기 violation=true`)
- **가설 2 (기각)**: 시나리오 입력 파일 `l1.json` 자체에 `RESUME_CONFIRM` 신호가 누락되어 정지 후 복구 절차가 실행되지 않았다.
  - **근거 로그 줄**: `L2`, `L4` (`L2`에서 이미 `violation=true`가 발생했고, `L4`에 `RESUME_CONFIRM` 신호가 존재함)
