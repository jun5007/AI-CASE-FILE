# QLoRA 학습 재현 기록

## Current submission status (2026-12-13)

V1/V2 tokenized datasets and V1/V2/V3 trained adapters
are now included in the repository.
All seven local tokenized dataset files passed SHA256 checks.
V1/V2 trainer preflight passed.
V3 trainer syntax and dataset integrity passed.

See [training reproduction guide](TRAINING_REPRODUCTION.md).
Independent GPU retraining has not been performed.

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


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
- 이 절은 당시 준비 조건 기록이다. 현재 V1/V2 토큰화 데이터와 V1/V2/V3 어댑터는 포함되며, V3 학습 데이터는 이용자가 별도 승인받아야 한다. 배포 및 학습 이용권한은 자료별로 확인해야 한다.

사본 3개는 AST 문법 검사 통과. 학습 재실행 및 동일 결과 재현은 미검증. 원본의 step별 로그는 [V1](../research/evidence/training_v1.json), [V2](../research/evidence/training_v2.json), [V3](../research/evidence/training_v3.json)에 보존된 필드를 확인할 수 있다.

## 학습 데이터 공식 출처

[AI Hub 페르소나 대화 (71302)](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=&currMenu=115&dataSetSn=71302&topMenu=100) — V3 학습 데이터 출처. C.R.I.M.E.는 V2 합성 데이터 설계 참고 자료이며 원문 직접 학습은 하지 않았다. 자료별 공식 링크, 신청 조건, 사용 범위 및 manifest는 [데이터 구성과 이용 범위](../docs/DATASET.md#공식-데이터-출처-및-접근-방법)를 확인한다.


## 추가 재현 자료

[전처리 코드](preprocessing/README.md), [데이터 해시 검증 및 환경 가이드](../reproducibility/README.md), [모델 카드](../models/MODEL_CARD.md). 초기 후보 생성 성공과 실제 최종 학습 재현은 구분한다. V1/V2 승인 기록은 사본의 코드 해시와 일치하는 신규 승인 없이는 재사용할 수 없다.
