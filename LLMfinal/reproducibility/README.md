# 연구 재현 안내 (2026-12-11)

## Current submission status (2026-12-15)

Quick file-only inspection: `python reproducibility/check_submission.py --metadata-only` from LLMfinal. The full submission checker passed 236 checks in an anonymous fresh clone of the original public tree and in the locally redacted candidate. It does not execute models. V3 inputs and maps are excluded from the candidate history. V1/V2 verification defaults resolve submitted datasets/ directories; for authorized historical V3 input use `verify_dataset.py v3_tokenized --directory /path/to/authorized/tokenized`. A new map-free pipeline is available in prepare_v3_from_aihub.py. See the main guide and GETTING_STARTED.md for scope.

Current reproduction entry points:
- prepare_runtime.py
- setup_linux_runtime.sh
- launch_final_game.sh
- download_base_models.py
- download_training_model.py
- prepare_training.py
- reproduce_v3_dataset.py

Windows runtime preparation and training data checks passed.
Both shell scripts passed Bash syntax checks.
Independent Linux installation and GPU execution remain unverified.
See [current submission guide](../README.md).

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


**현 상태: V1 초기 후보 재현 성공; 전체 학습 재현 미완료.** 원본 연구 기록과 새로 수행한 확인을 구분한다.

## 1. 바로 확인할 수 있는 것
```bash
python reproducibility/verify_dataset.py v1_initial_candidate
python reproducibility/verify_environment.py --gpu
```
첫 명령은 동봉한 초기 후보 3개 파일의 원래 해시 및 레코드 수를 비교한다. 두 번째는 관측 환경과 비교하며 불일치 또는 미설치 시 실패를 반환한다. 패키지 설치나 GPU 학습은 수행하지 않는다.

## 2. 승인받은 데이터 및 모델 준비
- [Data Card](../datasets/DATA_CARD.md) / [데이터 출처](../docs/DATASET.md). 직접 승인받아 데이터를 확보한다. AI Hub 원문·가공본은 커밋 금지.
- [전처리 코드](../training/preprocessing/README.md). V1/V2 최종 검수본은 등록했으며, V2 최종 중간 데이터 및 V3 원본 전처리 코드는 미확보다. 학교 서버의 승인된 원본을 복구해야 한다.
- [Base Model](../models/README.md)의 고정 revision을 `private/models/Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218`에 준비한다. 다운로드 전 디스크 용량과 라이선스를 확인한다. 다운로드/모델 해시 검증은 이번에 수행하지 않았다.
- [기록된 환경](expected_environment.json), [학습 패키지](../training/requirements.txt) 참고. CUDA wheel 및 설치 가능 여부, TRL 버전과 템플릿 일치는 별도 확인해야 한다.

## 3. 데이터 바이트 확인

등록된 검수본 확인 (LLMfinal 기준):
```bash
python reproducibility/verify_dataset.py v1_reviewed --directory datasets/v1_reviewed
python reproducibility/verify_dataset.py v2_reviewed --directory datasets/v2_reviewed
```
2026-12-12 원격 파일 SHA-256 및 행 수 5/5 일치 확인. 토큰화 실행 전 기존 스크립트가 요구하는 private/ 경로로 별도 복사하고 원본을 덮어쓰지 않는다.
각 버전의 실제 입력은 후보 데이터가 아니라 토큰화된 train/dev/test 파일이다. 승인된 파일이 준비되면 `python reproducibility/verify_dataset.py v1_tokenized` (또는 `v2_tokenized`, `v3_tokenized`)를 사용한다. `--directory`로 실제 로컬 경로 지정 가능. `v1_reviewed`, `v2_reviewed`, `v3_processed` 그룹도 제공한다. 일치하지 않으면 학습을 중단한다.

## 4. GPU 학습 준비
저장소 루트를 `AI_CASE_PROJECT_ROOT`로 설정하고 [학습 코드 안내](../training/README.md)의 원본 구조를 따른다. V1/V2는 `--mode preflight`로 먼저 확인한다. 원본 학습 승인 기록은 현재 사본용으로 재사용할 수 없다(실행기 SHA가 바뀜). 데이터 검수, GPU 및 서비스 유지보수 승인 후 새 승인 기록을 적법하게 확보해야 하며 검사를 우회하지 않는다. V3는 별도 preflight 옵션이 없고 직접 실행하면 학습에 진입하므로 데이터 해시·GPU·승인 확인 전 실행 금지. GPU 학습은 이번에 수행하지 않았다.

## 5. 결과 비교
[기대 설정·학습 결과](expected_metrics.json)와 새 실행의 데이터 개수, steps, loss, GPU 메모리 및 어댑터 해시를 비교한다. 동일 시드라도 GPU·라이브러리의 비결정성 때문에 동일 바이트 가중치가 보장되지 않는다. 새 응답의 독립적 의미 품질 평가는 별도로 수행한다.

## 6. 검증 기록
[validation.json](validation.json) — 당시 로컬 후보 재생성, 해시 검사, 실패 경로 테스트 및 소스 문법 검사 결과를 기록한 역사적 문서다. 전체 학습/배포 재현은 현재도 미검증이다. 최신 공개 검토 범위는 [공개 제출 안전성 점검](../docs/PUBLIC_RELEASE_AUDIT_20261215.md)을 따른다.

## 7. 벤치마크 복원 검증 (2026-12-12)

2026-12-12: 11월 26일 백업의 원본 벤치마크 JSON 7개 복원 후 임시 복원 사본에서 전체 pytest 429개 재실행 결과 427 통과 / 2 실패(28.16초). 이전 실패 중 벤치마크 누락 관련 33개는 별도 재실행에서도 모두 통과(13.30초). 남은 실패 원인은 원본 파일 2개 누락이며 전체 최신 LLM 게임 실행 및 GPU 재학습 성공을 의미하지 않는다.

[원본 파일 및 검증 결과](recovered_benchmarks_manifest.json) · [미등록 평가 원본 인벤토리](../research/evaluation_backup_inventory.json). 기존 validation.json은 12월 11일 역사적 기록으로 유지한다.
