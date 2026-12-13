# UR5e 협업 인계 안전 시뮬레이션

```bash
cd ~/oki_838
uv run pytest -q
```
## 3. 상태 전이 로그 재생 (`scripts/replay_transitions.py`)

```bash
cd ~/oki_838
uv run python scripts/replay_transitions.py logs/N1.jsonl
uv run python scripts/replay_transitions.py logs/F1.jsonl
```

## 4. 정지·재개 소요 시간 및 스텝 비교 (`vs N1`)
- `REPORT.md`의 **5. 정지·재개 소요 시간 및 스텝 비교 (vs N1 기준선)** 표에서 `N1` (`5`스텝, `5.000 s`) 대비 `F1~F4`의 스텝 수, 정지/재개 스텝 수, 소요 시간 차이를 확인할 수 있습니다.

## 3. 상태 전이 로그 재생 (`scripts/replay_transitions.py`)

```bash
cd ~/oki_838
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/N1.jsonl
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/F1.jsonl
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/F1.jsonl --step
```
