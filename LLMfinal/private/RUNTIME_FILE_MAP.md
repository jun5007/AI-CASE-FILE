# 최종 런타임 파일 구성표

## 실행 흐름

1. `reproducibility/prepare_runtime.py`가 새 격리 폴더를 만든다.
2. 현재 구현은 Git에 추적된 `source/`와 `private/` 파일을 해당 폴더로 복사한다.
3. Git LFS에서 받은 V1/V2/V3 GGUF 어댑터를 지정된 런타임 경로에 복사하고 SHA-256을 확인한다.
4. `reproducibility/setup_linux_runtime.sh`가 Python 환경 2개, llama.cpp CUDA 빌드, 추론용 기반 모델을 준비한다.
5. `reproducibility/launch_final_game.sh`가 LLM 서버, 임베딩 서버, 게임 API를 실행한다.

## 실행 스크립트가 지정하는 핵심 경로

| 역할 | 저장소 경로 또는 파일 |
|---|---|
| 최종 FastAPI 진입점 | `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py` |
| V4 compact actor 통합 | 같은 폴더의 `v4_compact_actor_game_app.py` |
| V4 unified 통합 | 같은 폴더의 `v4_unified_r3_game_app.py`, `v4_unified_game_app.py` |
| V3 게임 기반 모듈 | 같은 폴더의 `v3_game_r4_app.py` 및 해당 import 의존성 |
| 런타임 복구·검증 패치 | 같은 폴더의 `final_runtime_recovery_v1.py` |
| VLM integration | `private/vlm_integration/`의 transport, validator, RAG, memory 및 worker 모듈 |
| Scene worker | `private/vlm_integration/qwen3_vl_worker_v4_headroom6000_wha6ygx6.py` |
| Object worker | `private/vlm_integration/qwen3_vl_worker_v3_headroom6000_mkyhg369.py` |
| OCR worker | `private/vlm_integration/qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py` |
| Resident VLM client/worker | `private/vlm_integration/resident_vlm_client.py`, `private/vlm_integration/qwen3_vl_resident_worker.py` |
| Python 게임 코어 | `source/src/ai_case_file/` |
| 실행용 어댑터 | `models/v1`, `models/v2`, `models/v3`의 GGUF 변환본 |

위 표는 실행 스크립트와 최종 진입점에서 확인한 주요 경로다. Scene·Object/Evidence·OCR 요청은 현재 상주 Qwen3-VL 프로세스와 제한된 FIFO 큐를 공유하며, 최초 요청에서 모델을 로드하고 이후 요청은 같은 프로세스를 재사용한다. 전체 transitive import 및 런타임 동적 참조를 완전히 나열한 파일별 폐쇄 목록은 아니다.

## 실행에는 필요하지 않은 것으로 구분되는 연구 자료

- V1/V2/V3 학습 코드와 전처리 스크립트는 학습 재현 자료다. 기존 어댑터를 이용한 추론을 시작할 때 다시 학습할 필요는 없다.
- `*_backup_*`, `*_before_*`, 구형 `v3_game_*` 등은 개발 이력 후보이다. 이 이름만으로 실제 미사용을 확정하지 않는다.
- `deployment_ultimate_*/backup/` 및 실험별 평가 폴더는 별도 실험·복구 자료로 구분한다.

## 아직 파일을 이동하지 않은 이유

현재 `prepare_runtime.py`는 `source/`와 `private/` 전체를 복사하며, 일부 최종 모듈은 같은 폴더의 다른 모듈을 import하거나 런타임 상대 경로를 사용한다. 전체 의존성 그래프가 검증되지 않은 상태에서 파일을 옮기면 최종 게임 실행을 손상시킬 수 있다.

따라서 이번 커밋에서는 **실행 진입점과 보존 이력을 문서로 분류했지만, Python 파일은 이동·삭제하지 않았다.** 실제 물리적 분리는 의존성 폐쇄를 확인하고 `prepare_runtime.py`를 선택 복사 방식으로 함께 변경한 뒤, 테스트와 새 런타임 준비 검사를 통과시켜야 한다.
