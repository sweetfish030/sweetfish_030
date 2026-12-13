
# UR5e 협업 인계 안전 시뮬레이션

UR5e 협동로봇 인계 작업 시뮬레이션의 안전 제약 조건(C-01~C-06), 6상태 전이 로직, 시나리오 로그 분석 및 검증 결과를 정리한 저장소입니다.

## 1. 환경 및 테스트 실행

cd ~/oki_838
PYTHONPATH=. uv run pytest -q

## 2. MuJoCo 시뮬레이션 및 거리·속도 로그

- 워크셀 모델 및 안전 로직은 cobot_handoff/ 패키지와 assets/menagerie/universal_robots_ur5e/ur5e.xml을 사용합니다.
- 시간대별 거리 및 속도 비율 기록은 logs/speed_distance.csv(0.5s 간격 21행, 0.0s~10.0s)에서 확인할 수 있습니다.

## 3. 상태 전이 로그 재생 (scripts/replay_transitions.py)

cd ~/oki_838
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/N1.jsonl
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/F1.jsonl
PYTHONPATH=. uv run python scripts/replay_transitions.py logs/F1.jsonl --step

## 4. 정지·재개 소요 시간 및 스텝 비교 (vs N1)

- REPORT.md의 5. 정지·재개 소요 시간 및 스텝 비교 (vs N1 기준선) 표와 안전 임계값(1.05, 0.75, 1.60, 0.67), 주입 기록 해시(047fe028d47df04eed508c347868b87c0743c7bc1c69f3b6decf56f792787a72) 분석 내용을 확인할 수 있습니다.
