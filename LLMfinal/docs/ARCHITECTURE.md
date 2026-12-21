# Architecture and Trust Boundaries

상태 기준: 2026-12-21  
이 문서는 공개 저장소의 현재 코드·실행 스크립트·검증 기록을 연결한 기술 안내다. 개념도는 코드 경로를 설명하기 위한 것이며, 독립 GPU 환경에서 전체 시스템을 새로 실행했다는 뜻은 아니다.

## 1. 먼저 구분해야 할 두 실행 경로

이 저장소에는 목적이 다른 두 구현 층이 함께 있다.

| 구분 | 위치 | 목적 | 검증 범위 |
|---|---|---|---|
| 공개 CPU 코어 | `LLMfinal/source/` | 결정론적 사건 엔진, FastAPI API, 검증 로직, CPU 데모와 테스트 | GitHub Actions의 CPU 테스트 대상 |
| 최종 AI 통합 런타임 | `LLMfinal/private/` | Qwen 대화, 임베딩 검색, VLM 관찰, 최종 복구 버전의 통합 실행 | 학교 서버 기록과 보존 로그가 있음. 독립 Linux GPU 전체 실행은 미검증 |

`private/`는 폴더 이름일 뿐 GitHub의 비공개 영역이 아니다. 저장소가 Public이므로 이 경로의 모든 추적 파일은 공개되어 있다.

CPU 데모는 규칙 기반이며 Qwen LLM/VLM 추론을 수행하지 않는다. 실제 AI 추론을 확인하려면 [시작 가이드](../GETTING_STARTED.md)의 Linux NVIDIA GPU 절차를 별도로 따라야 한다.

## 2. 최종 AI 런타임의 실제 진입점

실제 GPU 런타임은 다음 진입점을 사용한다.

`private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py:app`

이 파일은 `v4_compact_actor_game_app.py`에서 FastAPI 앱과 게임 객체를 가져온 뒤 `final_runtime_recovery_v1.install()`을 호출한다. 복구 모듈은 원본 파일을 덮어쓰지 않고 프로세스 안에서 다음 연결을 설치한다.

- VLM scene/object/OCR worker 경로 연결
- VLM transport의 복구 실행 경로 연결
- 증거 사실 선택과 증거 ID 매핑 검증 보강
- 기존 grounding 검증기 유지

실행 스크립트는 [launch_final_game.sh](../reproducibility/launch_final_game.sh)다. 런타임 준비는 [prepare_runtime.py](../reproducibility/prepare_runtime.py)가 수행한다.

## 3. 실제 AI 런타임 구성

독립 Linux 실행 스크립트는 세 개의 로컬 프로세스를 준비한다.

| 구성요소 | 기본 포트 | 모델/역할 |
|---|---:|---|
| LLM 서버 | 8767 | Qwen3-8B Q4_K_M, 용의자 대화 생성, V1/V2/V3 LoRA 어댑터 |
| Embedding 서버 | 8783 | Qwen3-Embedding-0.6B Q8_0, Dense RAG 후보 검색 |
| 게임 API | 8785 | FastAPI 최종 런타임 및 브라우저 UI |

VLM은 게임 API에서 worker/transport 경로를 통해 호출한다.

| VLM 경로 | 코드에서 지정한 worker |
|---|---|
| Scene 관찰 | `qwen3_vl_worker_v4_headroom6000_wha6ygx6.py` |
| Object 관찰 | `qwen3_vl_worker_v3_headroom6000_mkyhg369.py` |
| Evidence OCR | `qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py` |

기반 모델은 Git LFS 어댑터와 별도다. 현재 실행 가이드는 Qwen3-8B, Qwen3-Embedding-0.6B, Qwen3-VL-2B-Instruct 모델을 별도로 준비하도록 안내한다. 기존 어댑터로 추론할 때 QLoRA 재학습은 필요하지 않다.

## 4. 요청과 데이터 흐름

```mermaid
flowchart TD
    U[사용자 / 브라우저] --> API[FastAPI 최종 게임 앱]
    API --> STATE[세션 상태와 조사 이력]
    STATE --> DISC[발견한 증거만 허용]
    DISC --> FACT[서버 소유 Evidence Fact Registry]
    FACT --> RAG[Sparse Retrieval]
    RAG -->|검색 결과 부족| DENSE[Dense Embedding Fallback]
    RAG --> DIALOGUE[Qwen3 대화 생성]
    DENSE --> DIALOGUE
    DIALOGUE --> CHECK[응답·근거·시간 검증]
    API --> VLM[Qwen3-VL 관찰 worker]
    VLM --> UNVERIFIED[미검증 관찰 기록]
    CHECK --> REPORT[추론 보고서]
    REPORT --> PYTHON[Python 결정론적 판정]
    REPORT --> JUDGE[별도 비점수 Judge 의견]
```

### 구성요소별 책임

| 구성요소 | 구현 위치 | 책임 |
|---|---|---|
| CPU 사건 엔진 | `source/src/ai_case_file/engine.py` | 증거 발견 상태, 제출 증거, 결정론적 판정 |
| 사실 레지스트리 | `source/src/ai_case_file/evidence_grounding.py` | 사건 사실 스키마, 발견된 증거 범위, 시간·행위 주장 검증 |
| 공개 코어 RAG 어댑터 | `source/src/ai_case_file/rag_adapter.py` | 발견된 증거의 사실 검색과 선택 검증 |
| 최종 Adaptive RAG | `private/vlm_integration/adaptive_rag.py` | Sparse 검색을 먼저 수행하고 필요 시 Dense fallback |
| 최종 복구 패치 | `private/.../game_v3/final_runtime_recovery_v1.py` | 사실 선택과 증거 ID 연결 검증, VLM worker 연결 |
| 세션별 관찰 메모리 | `private/vlm_integration/investigation_memory.py` | 세션·사건 범위로 관찰 기록을 분리하고 미검증 상태 유지 |
| 별도 Judge | `source/src/ai_case_file/judge.py` | 추론 과정에 대한 비점수 피드백; 객관 판정 변경 불가 |
| 최종 판정 보안 | `private/vlm_integration/verdict_security.py` | 정답 타임라인과 진실 공개 경로를 판정 조건에 연결 |

## 5. 신뢰 경계와 안전 설계

### 발견한 증거만 검색 가능

RAG와 사실 레지스트리는 세션에서 발견한 증거 ID를 기준으로 후보를 제한한다. 모델이 알 수 없는 증거 ID를 선택하거나 발견하지 않은 증거를 인용하면 검증 단계에서 거부한다.

### VLM 관찰은 확정 증거가 아님

이미지 모델의 관찰은 `unverified` 상태로 저장된다. 현재 메모리 구현은 VLM 관찰을 그 자체로 증거 해금, 최종 판정 또는 RAG 근거로 승격하지 않도록 필드를 고정한다.

### 최종 판정은 Python이 담당

LLM은 대화와 설명을 생성하지만, 사건 해결 여부 및 필수 증거 충족은 서버 측 규칙으로 판정한다. 별도 Judge는 설명과 개선 의견을 제공하는 비점수 평가자이며 정답이나 Python 판정값을 덮어쓰지 않는다.

### 공개 소스는 비밀 저장소가 아님

`source/cases/private/`에는 사건 정답·truth·evaluation 관련 파일이 있다. 경로명에 private가 있어도 공개 저장소에서 감춰지지 않는다. 따라서 현재 저장소는 코드와 연구 과정을 공개하는 포트폴리오이며, 소스 분석이 불가능한 상용 비밀 사건 서버로 간주하면 안 된다. 라이브 API의 정상 요청 경로에 적용되는 공개 제한과 공개 소스 자체의 비밀성은 서로 다른 문제다.

## 6. 재현과 테스트 범위

| 검사/기록 | 확인하는 것 | 확인하지 않는 것 |
|---|---|---|
| `check_submission.py --metadata-only` | 필수 파일, 문법, 링크, 기록 데이터·지표, LFS 포인터 메타데이터, DOCX/PPTX 구조 | 실제 LFS 가중치 바이트, 모델 추론, GPU 학습, 의미 품질, 데이터 재배포 권한 |
| `python -m pytest tests -q` in `LLMfinal/source` | 공개 CPU 코어의 API·엔진·검증 회귀 테스트 | 최종 V4 GPU 런타임의 종단 간 실행 |
| 보존된 434개 서버 테스트 결과 | 당시 서버 환경에서 저장된 테스트 실행 기록 | 현재 독립 GPU 환경에서 같은 조건으로 재실행했다는 증거 |
| Windows CPU 재현 기록 | 규칙 기반 CPU 데모의 독립 실행 기록 | 실제 Qwen LLM/VLM 추론 |

GitHub Actions의 실제 job 결과는 [Actions 탭](https://github.com/jun5007/AI-CASE-FILE/actions)에서 최신 커밋 기준으로 확인한다.

## 7. 명시적으로 남아 있는 한계

- 독립 Linux NVIDIA GPU 환경의 전체 설치·게임 플레이는 아직 검증되지 않았다.
- 새 GPU 환경에서 QLoRA 재학습은 수행되지 않았다.
- V3 AI Hub 원본·가공본·토큰화 입력과 복원 매핑은 권리·이용 승인 조건 때문에 저장소에 포함되지 않는다. 따라서 과거 V3 데이터 선택을 승인된 원본 없이 동일하게 재현할 수 없다.
- V1/V2 최종 검수 문장의 전수 출처 확인과 모델 출력의 원문 누출 가능성은 전수 검증 완료로 주장하지 않는다.
- 플레이스홀더 이미지는 실제 화면·실제 추론 결과·학습 곡선의 증거가 아니다.
- 현재 런타임 준비 스크립트는 `source/`와 `private/`의 추적 파일을 폭넓게 복사한다. 전체 의존성 폐쇄를 검증하기 전에는 오래된 파일을 단순 삭제·이동하지 않는다.

상세 실험과 데이터 공개 범위는 [EXPERIMENTS](EXPERIMENTS.md), [DATA_CARD](../datasets/DATA_CARD.md), [RELEASE_REVIEW](RELEASE_REVIEW.md), [PUBLIC_RELEASE_AUDIT](PUBLIC_RELEASE_AUDIT_20261215.md)를 참고한다.
