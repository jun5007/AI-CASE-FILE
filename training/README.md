# QLoRA 학습 재현 기록

V1, V2 R1, V3 fast 학습에 사용한 실제 스크립트의 검토 사본이다. 알고리즘과 설정은 그대로 유지하고 학번 포함 서버 절대 경로만 `AI_CASE_PROJECT_ROOT` 환경변수로 일반화했다. [원본/사본 해시](../research/source_manifest.json).

| 버전 | 스크립트 | 학습 개수 | steps |
|---|---|---:|---:|
| V1 | [train](v1/train_qwen3_8b_persona.py) | 96 | 48 |
| V2 R1 | [train](v2/train_qwen3_8b_persona_v2_r1.py) | 159 | 80 |
| V3 fast | [train](v3/train_v3_fast.py) | 1,000 | 250 |

세 버전은 별도 모델 학습이며 V1→V2→V3 연속 학습이라고 표현하지 않는다. V1/V2는 `--mode preflight` 기본, `--mode train`은 원본 승인/데이터/GPU 확인 이후 실행한다. V3는 실행 시 학습 루틴으로 들어가므로 준비·승인 전 실행하지 않는다.

## 준비 조건

- 원본 서버와 동일한 Qwen3-8B 모델 및 토크나이저 스냅샷, 승인된 전처리 데이터와 manifest.
- 루트 경로 `AI_CASE_PROJECT_ROOT` 지정. 스크립트는 원본의 `private/` 데이터/출력 구조를 기대한다.
- GPU 및 패키지 버전: [개발 환경](../docs/DEVELOPMENT_ENVIRONMENT.md).
- 원본 학습 데이터·어댑터 가중치 미포함. 배포 및 학습 이용권한 별도 확인 필요.

사본 3개는 AST 문법 검사 통과. 학습 재실행 및 동일 결과 재현은 미검증. 원본의 step별 로그는 [V1](../research/evidence/training_v1.json), [V2](../research/evidence/training_v2.json), [V3](../research/evidence/training_v3.json)에 보존된 필드를 확인할 수 있다.
