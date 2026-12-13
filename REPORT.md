# UR5e 협업 인계 안전 시뮬레이션 보고서

- 사고 시나리오: L1, L2, L3 (`incidents/` — `l1~l3.json`, `l1~l3.jsonl`, `timeline_l1~l3.md`, `injection_record.md`)
- 안전 제약: C-01~C-06 (`constraints.csv`, `constraints_changelog.md`)
- 회귀 로그: `logs/regression_incidents.log`, `logs/regression_baseline.log` (pytest exit=0)

## 5. 정지·재개 소요 시간 및 스텝 비교 (vs N1 기준선)

| 시나리오 | 총 스텝 | 총 소요 시간 (스텝당 1.000s 가정) | 정지 스텝 | 재개 스텝 | 스텝 차이 (vs N1) | 시간 차이 (vs N1) |
| --- | --- | --- | --- | --- | --- | --- |
| N1 (기준선) | 5 | 5.000 s | 0 | 0 | 0 | +0.000 s |
| F1 | 5 | 5.000 s | 2 | 1 | 0 | +0.000 s |
| F2 | 6 | 6.000 s | 2 | 1 | +1 | +1.000 s |
| F3 | 7 | 7.000 s | 2 | 1 | +2 | +2.000 s |
| F4 | 7 | 7.000 s | 2 | 1 | +2 | +2.000 s |
