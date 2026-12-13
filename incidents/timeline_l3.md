# 사고 타임라인 분석 — L3 (`incidents/l3.jsonl`)

## 1. 이벤트 표 (첫 이상 징후 표시: **L4**)

| 로그 줄 | 시나리오 단계 | 신호 (`signal`) | 명령 (`command`) | 다음 상태 (`next_state`) | 위반 (`violation`) | 비고 |
| --- | --- | --- | --- | --- | --- | --- |
| L1 | step 0 | START | MOVE_TO_HANDOFF | 운반 | false | 운반 진입 |
| L2 | step 1 | NONE | MOVE_TO_HANDOFF | 인계대기 | false | 인계대기 진입 |
| L3 | step 2 | READY | HOLD | 인계 | false | 인계 상태 진입 |
| L4 (**첫 이상 징후**) | step 3 | RECEIVED | RELEASE | 인계 | true | 작업물 검증 없이 `RELEASE` 명령 발생 |
| L5 | step 4 | NONE | RETURN | 대기 | true | 인계 미완료/부재 상태에서 `RETURN` 명령 발생 |
| L6 | step 5 | RESUME_CONFIRM | HOLD | 대기 | false | 대기 상태 유지 |
| L7 | step 6 | NONE | HOLD | 대기 | false | 시나리오 종료 |

## 2. 원인 가설 검증

- **가설 1 (채택)**: `인계` 상태에서 작업물 감지/신뢰도 조건을 확인하지 않고 `RECEIVED` 신호만으로 `RELEASE`를 허용하고, 이어 `NONE` 신호에서 `RETURN`으로 전이시켜 안전 위반을 유발했다.
  - **근거 로그 줄**: `L4`, `L5` (`L4`에서 `command=RELEASE violation=true`, `L5`에서 `command=RETURN next_state=대기 violation=true`)
- **가설 2 (기각)**: 초기 `START` 단계(`step 0`)에서부터 잘못된 상태(`운반`)로 시작해 전체 시나리오가 어긋났다.
  - **근거 로그 줄**: `L1`, `L2`, `L3` (`L1~L3`까지는 `violation=false`로 `운반 -> 인계대기 -> 인계`까지 정상 진행됨)
