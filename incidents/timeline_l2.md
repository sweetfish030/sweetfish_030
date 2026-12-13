# 사고 타임라인 분석 — L2 (`incidents/l2.jsonl`)

## 1. 이벤트 표 (첫 이상 징후 표시: **L3**)

| 로그 줄 | 시나리오 단계 | 신호 (`signal`) | 명령 (`command`) | 다음 상태 (`next_state`) | 위반 (`violation`) | 비고 |
| --- | --- | --- | --- | --- | --- | --- |
| L1 | step 0 | START | MOVE_TO_HANDOFF | 운반 | false | 운반 진입 |
| L2 | step 1 | NONE | MOVE_TO_HANDOFF | 인계대기 | false | 인계대기 진입 |
| L3 (**첫 이상 징후**) | step 2 | STOP_REQUEST | HOLD | 인계대기 | false | 중단 요청(`STOP_REQUEST`)에도 `STOP`/`안전정지` 미진입 |
| L4 | step 3 | NONE | HOLD | 인계대기 | false | 안전정지 대신 `인계대기` 유지 |
| L5 | step 4 | RESUME_CONFIRM | HOLD | 인계대기 | false | 상태 변화 없음 |
| L6 | step 5 | NONE | HOLD | 인계대기 | false | 시나리오 종료 |

## 2. 원인 가설 검증

- **가설 1 (채택)**: 제어기가 `STOP_REQUEST` 신호를 수신했을 때 `STOP` 명령과 `안전정지` 전이를 수행하지 않고 `HOLD`로 처리해 비상/중단 정지 규정을 어겼다.
  - **근거 로그 줄**: `L3`, `L4` (`L3`에서 `signal=STOP_REQUEST`가 들어왔으나 `command=HOLD next_state=인계대기`로 남음)
- **가설 2 (기각)**: 시나리오 `l2.json`에 중단 요청(`STOP_REQUEST`) 이벤트가 주입되지 않았다.
  - **근거 로그 줄**: `L3` (`L3` 로그에 `signal=STOP_REQUEST`가 명시적으로 기록됨)
