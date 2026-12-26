# AI CASE FILE — LLM 기말 프로젝트

**LLM·VLM·RAG 기반 한국어 대화형 추리 게임**  
순천향대학교 AI빅데이터학과 | 작성자: 이석준  
최종 시스템: `V4-R4-Final-Recovery-V1` | 제출 폴더: `LLMfinal/`

이 저장소는 플레이어가 자연어로 용의자를 심문하고 증거를 조사하는 추리 게임 프로젝트의 코드, 공개 가능한 데이터, 학습 어댑터, 실험 기록, 보고서와 발표자료를 제공한다.

> **공개 폴더 안내:** private/는 개발 당시 사용한 경로명일 뿐 비공개 영역이 아니다. 저장소가 Public이므로 이 폴더의 코드도 누구나 열람할 수 있다. 이 폴더에 비밀키·개인정보·재배포 제한 데이터가 있다고 가정하거나 추가하지 않는다.

## 교수님 빠른 검토

| 확인 순서 | 자료 | 무엇을 볼 수 있나 |
|---|---|---|
| 1. 프로젝트 결과 | [최종 결과보고서 Word](docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx) | 목적, 구현, 실험, 실패 사례와 한계 |
| 2. 발표 | [최종 발표자료 · 48장](presentation/AI_CASE_FILE_최종.pptx) | 시연 페이지를 제외한 최종 발표자료 48장 |
| 3. 실행 | [시작 가이드](GETTING_STARTED.md) | 파일 점검, CPU 규칙 기반 체험, 실제 GPU 게임 실행 경로 |
| 4. 코드 | [게임 소스](source/) · [런타임 코드 구성표](private/RUNTIME_FILE_MAP.md) · [학습 코드](training/) | 서비스, 전처리, 학습 및 평가 구현 |
| 5. 데이터·모델 | [Data Card](datasets/DATA_CARD.md) · [모델 카드](models/MODEL_CARD.md) · [모델 해시](models/trained_model_manifest.json) | 데이터 출처·공개 범위, 어댑터 구성과 무결성 |
| 6. 검증 근거 | [원본 실험 기록](research/verified_originals/) · [공개 감사 기록](docs/PUBLIC_RELEASE_AUDIT_20261215.md) | 보존된 실험 근거, 공개 범위와 미검증 항목 |
| 7. 기술 검토 | [아키텍처](docs/ARCHITECTURE.md) · [기술 검토 가이드](docs/REVIEWER_GUIDE.md) · [최종 GPU 런타임 코드 감사](docs/FINAL_RUNTIME_CODE_AUDIT_20261221.md) · [상주 VLM 워커 구현](docs/RESIDENT_VLM_WORKER_20261221.md) · [실제 GPU 검증 절차](docs/GPU_RUNTIME_VALIDATION_20261221.md) | 실제 런타임 진입점, 상주 VLM 워커와 GPU 검증 절차 |

문서와 발표자료는 설치 없이 GitHub에서 열람할 수 있다. 실제 게임 실행은 별도 환경 구성이 필요하다.

## 프로젝트 한눈에 보기

| 구성 | 적용 기술 및 역할 |
|---|---|
| 용의자 자유 심문 | Qwen3-8B, QLoRA 페르소나 어댑터, V2/V3 혼합 추론 |
| 증거 검색 | Sparse Retrieval, Adaptive Dense RAG, Qwen3-Embedding-0.6B |
| 이미지 관찰 | Qwen3-VL-2B-Instruct; 관찰 정보와 확정 사건 사실을 분리 |
| 대화 맥락 | 대화·조사 메모리, 응답 검증 |
| 최종 판정 | Python 결정론적 채점, LLM Judge의 별도 의견 |
| 서비스 | FastAPI 및 웹 인터페이스 |

```mermaid
flowchart TD
    A["플레이어 질문 · 증거 조사"] --> B["FastAPI 세션 및 사건 상태"]
    B --> C["증거 공개 규칙 · 지식 경계"]
    B --> D["대화 메모리 · Adaptive RAG"]
    D --> E["Qwen3-8B · 페르소나 어댑터"]
    E --> F["응답 검증"]
    B --> G["Qwen3-VL 이미지 관찰"]
    B --> H["보고서 평가"]
    H --> I["Python 객관 채점"]
    H --> J["LLM Judge 별도 의견"]
```

[상세 아키텍처](docs/ARCHITECTURE.md) · [개발 이력](docs/DEVELOPMENT_HISTORY.md)

## 핵심 실험 결과

| 실험 | 기록된 결과 | 해석상 주의 |
|---|---|---|
| V1 파인튜닝 | 별도 시험 24개에서 Assistant NLL 3.171 → 0.659 | 참조 답변 예측 개선이며 추리 정확도 증명은 아님 |
| Adaptive RAG | Recall@3 84.375%, MRR@3 82.29% | 한 사건의 관련 질문 16개 기준 |
| 인물 구분 | Base/V1/V2 판별 5/15, 4/15, 6/15 | 파인튜닝만으로 충분한 구분을 달성하지 못함 |
| 학교 서버 검증 | 소스 테스트 434개 통과, 실제 VLM 분석 5/5 | 실행 성공과 의미적 정확도는 별개 |
| 독립 Windows CPU 검증 | 433개 통과, POSIX 전용 1개 제외, 실패 0개 | 규칙 기반 데모이며 Qwen 추론이 아님 |

검색 방식별 수치와 원본 순위는 [최종 결과보고서 Word](docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx)와 [보존된 RAG 결과](research/verified_originals/rag/evaluation_result.json)를 참고한다. 관련 질문 16개의 탐색적 질문별 비교에서 Adaptive−Sparse sign-flip p=0.125, Adaptive−Dense p=0.250, Adaptive−Hybrid p=1.000이었다. 표본이 작고 독립 시험군이 아니므로 통계적 우월성을 입증한 결과로 해석하지 않는다.

## 공개 데이터와 재현 범위 — 반드시 확인

- **V1/V2:** 최종 검수 데이터와 공개 가능한 토큰화 파일을 포함한다. 다만 모든 최종 검수 문장의 출처를 전수 확인한 것은 아니므로 [Data Card](datasets/DATA_CARD.md)의 검토 범위를 함께 확인한다.
- **V3:** AI Hub 페르소나 대화(044, 데이터셋 ID 71302)를 사용했다. 이용 승인 및 재배포 조건 때문에 원본 ZIP, 가공 대화, 토큰화 파일과 복원 매핑은 공개 저장소에 포함하지 않는다. 승인된 원본 확보 방법과 전처리·학습 코드는 제공하지만, 비로그인 사용자가 V3의 역사적 학습 입력 전체를 즉시 내려받아 그대로 재현할 수는 없다.
- **모델:** V1/V2/V3 학습 어댑터와 GGUF 변환본은 Git LFS로 제공한다. 기반 Qwen 모델은 별도 다운로드가 필요하다.
- **실행:** 독립 Windows 환경의 CPU 규칙 기반 체험과 파일 검사는 확인했다. 학교 서버에서 실제 LLM/VLM 실행 기록도 보존했다. 새 Linux GPU 환경에서 전체 게임을 처음부터 설치·실행하는 과정과 GPU 재학습은 독립 검증하지 않았다.
- **시각 자료:** 출처·공개 권리가 확인되지 않은 게임 화면과 PPT/보고서 이미지는 공개본에서 중립 플레이스홀더로 대체했다. 플레이스홀더는 실제 게임 화면이나 시연 증거가 아니다. [시각 자료 공개 범위](docs/IMAGE_PROVENANCE.md)를 참고한다.

## 작성자 기여 및 AI 도구 활용

작성자는 프로젝트 기획과 요구사항을 결정하고, 모델 응답·정량 지표·검색 결과·테스트 기록을 평가해 오류와 한계를 파악했다. 개선 요구사항과 우선순위를 정하고 수정 결과를 다시 검토했으며, 최종 PPT·결과보고서·기술 문서의 구성·작성·편집과 최종 검토를 담당했다. ChatGPT는 기술 조사·전략 검토·평가 결과 해석·문서 초안 및 문장 수정을, Codex는 코드 구현·디버깅·전처리·학습 및 평가 스크립트·테스트·GitHub 관리를 보조했다. [상세 기여 범위](docs/AI_USAGE_AND_CONTRIBUTIONS.md).

### 재현 목적에 따른 모델 필요 여부

| 확인·실행 목적 | 기반 모델 설치 |
|---|---|
| GitHub 소스·보고서·PPT 열람 | 필요 없음 |
| 메타데이터·파일 점검 | 필요 없음 |
| CPU 규칙 기반 게임 체험 | 필요 없음. 실제 LLM/VLM 추론은 수행하지 않음 |
| 전체 AI 기능 실행 | 기능별 실제 모델 필요 |
| QLoRA 재학습 | 전체 기반 모델, 승인된 학습 데이터와 GPU 환경 필요 |

전체 LLM·RAG·VLM 기능을 실제 모델로 실행하려면 다음 기반 모델을 별도로 준비한다. 기반 모델 가중치는 GitHub에 포함하지 않으며, 학습된 V1/V2/V3 LoRA 어댑터와 변환본은 Git LFS로 제공한다.

- **Qwen3-8B Q4_K_M GGUF:** 약 5.03GB — 용의자 대화 생성
- **Qwen3-Embedding-0.6B Q8_0 GGUF:** 약 0.64GB — 의미 기반 증거 검색
- **Qwen3-VL-2B-Instruct:** 약 4.26GB — 이미지 관찰

모델의 고정 리비전·파일 크기·SHA-256은 [기반 모델 다운로드 스크립트](reproducibility/download_base_models.py)에 기록되어 있다. 실행 준비는 [모델 안내](models/README.md)를 따른다. 이미 학습된 어댑터로 게임을 실행할 때는 재학습할 필요가 없다. 재학습에는 별도의 전체 Qwen3-8B 학습 가중치와 승인된 데이터가 필요하며, V3 역사적 학습 입력은 AI Hub 이용 승인 및 기존 매핑 확보가 필요하다.

## 문서와 실행 안내

- [GPU 없이 파일·실험 기록 점검 및 CPU 체험](GETTING_STARTED.md)
- [QLoRA 학습 재현 가이드](training/TRAINING_REPRODUCTION.md)
- [전체 재현 범위와 검증 상태](reproducibility/README.md)
- [최종 런타임 파일 구성표](private/RUNTIME_FILE_MAP.md)
- [데이터 출처 및 품질 검토](datasets/DATA_CARD.md)
- [모델 구성 및 출처](models/MODEL_CARD.md)
- [PPT 구성 및 공개본 차이](presentation/README.md)
- [작성자 기여 및 AI 도구 활용](docs/AI_USAGE_AND_CONTRIBUTIONS.md)
- [최종 제출 안전성 감사](docs/PUBLIC_RELEASE_AUDIT_20261215.md)
- [상주 Qwen3-VL 워커 구현 및 검증 범위](docs/RESIDENT_VLM_WORKER_20261221.md)
- [Linux/NVIDIA 실제 GPU 스모크 테스트](docs/GPU_RUNTIME_VALIDATION_20261221.md)

---

## 상세 목차

- [2. 연구 목적](#2-연구-목적)
- [3. 적용 기술](#3-적용-기술)
- [4. 학습 데이터와 모델](#4-학습-데이터와-모델)
- [5. 외부 데이터 출처](#5-외부-데이터-출처)
- [6. 게임 실행 환경 준비](#6-게임-실행-환경-준비)
- [7. 파인튜닝 재현](#7-파인튜닝-재현)
- [8. 실제 실험 및 실행 검증](#8-실제-실험-및-실행-검증)
- [9. 저장소 구성](#9-저장소-구성)
- [10. 검증 한계 및 제출 전 확인 사항](#10-검증-한계-및-제출-전-확인-사항)

---

## 2. 연구 목적

자연어 심문과 증거 기반 추론을 결합한 추리 게임에서
생성 모델의 역할 일관성, 지식 경계, 사실 근거 및
응답 안전성을 개선하는 것을 목적으로 한다.

## 3. 적용 기술

- Qwen3-8B 기반 한국어 대화 생성
- QLoRA 페르소나 파인튜닝 V1, V2 R1, V3 Fast
- V2/V3 Multi-LoRA 혼합 추론
- Sparse Retrieval 및 Adaptive Dense RAG
- Qwen3-Embedding-0.6B
- Qwen3-VL-2B-Instruct 기반 이미지 관찰
- 대화 및 조사 메모리
- Python 규칙 검증 및 LLM Judge
- FastAPI 기반 게임 서버와 웹 인터페이스

## 4. 학습 데이터와 모델

| Version | Train | Dev | Test | Steps | Training Loss |
|---|---:|---:|---:|---:|---:|
| V1 | 96 | 24 | 24 | 48 | 1.141539 |
| V2 R1 | 159 | 27 | - | 80 | 1.313831 |
| V3 Fast | 1000 | 200 | - | 250 | 2.036344 |

세 모델은 동일한 Qwen3-8B 기반에서 독립적으로 학습했다.
서로 다른 데이터의 학습 손실은 직접적인 성능 순위가 아니다.

공통 설정:

- NF4 4-bit, Double Quantization, BF16
- LoRA rank 8, alpha 16, dropout 0.05
- Learning rate 0.0001
- Batch size 1, gradient accumulation 4
- Trainable parameters 21,823,488
- Seed 42

V1/V2 최종 검수 데이터 330개와 실제 토큰화 파일을 포함한다.
V3 실제 학습 1,000개 및 검증 200개의 토큰화 파일과 복원 매핑은 최신 제출 트리에서 제외하고 승인된 로컬 연구 자료로 관리한다.
V1 초기 합성 후보는 실제 최종 학습 데이터와 구분한다.

V1/V2/V3 실제 학습 어댑터 3종과 GGUF 변환본 3종,
어댑터 설정 파일 3종을 포함한다.

- [모델 파일 및 해시](models/trained_model_manifest.json)
- [토큰화 데이터 해시](datasets/manifests/tokenized_dataset_manifest.json)
- [실제 학습 로그](research/verified_originals/training/)

## 5. 외부 데이터 출처

### C.R.I.M.E. Corpus

https://doi.org/10.7910/DVN/MLMB6E

V2 합성 데이터 설계를 위한 대화 특징 분석에 활용했다.
외부 영어 원문을 직접 학습하지 않았다.

### AI Hub 044. 페르소나 대화

https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302

V3 학습 데이터의 출처이다. 원본 ZIP과 전처리된 대화 원문은 저장소에 포함하지 않는다.
공식 사이트에서 이용 자격 및 조건에 따라 원본을 직접 확보한다.

현재 제출 방식: AI Hub 원본 ZIP·가공 대화·토큰화 파일·복원 매핑은 공개 제출 트리와 공개 Git 이력에서 제외한다. 자체 제작 전처리와 학습 코드 및 집계 결과, 학습 완료 모델은 보존한다. 이미 외부에 복제된 과거 이력까지 제거되는 것은 아니다.

- [공식 원본에서 새로운 V3 방식 학습 입력을 준비하는 코드](reproducibility/prepare_v3_from_aihub.py)
- [새 V3 방식 재학습 코드](training/v3/train_new_v3.py)

2026-12-13 Windows에서 당시 원본 ZIP과 매핑으로 6개 파일 SHA-256 일치를 확인했다. 정확한 역사적 V3 복원은 동일 ZIP, 승인된 기존 매핑 2개, Python 3.13.5 및 Transformers 5.22.1 환경이 필요하다. `reproduce_v3_dataset.py`에 `--sampling-map`, `--id-map`으로 외부 로컬 경로를 지정한다.

매핑 없이 공식 원본으로 재학습 방법을 확인하는 경우 (LLMfinal 폴더, 승인받은 로컬 원본, 새 외부 출력 경로 사용):

    python -m pip install transformers==5.22.1
    python reproducibility/prepare_v3_from_aihub.py --raw-zip /path/to/original.zip --output-dir /path/to/new_output

새 샘플링은 평점 4.8 이상, 서로 다른 대화 그룹, seed 42, 2/4개 발화, 최대 384토큰으로 학습 1,000/검증 200개를 목표로 한다. 원래 샘플 ID 및 선정 순서를 재현하는 것이 아니며 원본 실데이터에서 새 코드 실행은 미검증이다. 자세한 학습 방법은 [학습 안내](training/TRAINING_REPRODUCTION.md).

학습된 모델로 게임을 실행하는 데 AI Hub 원본 또는 재학습은 필요하지 않다.

- [V3 재현 결과](reproducibility/v3_windows_reproduction_result.json)
- [V3 재현 코드](reproducibility/reproduce_v3_dataset.py)

## 6. 게임 실행 환경 준비

지원 대상으로 구성한 환경:

- Ubuntu 24.04
- Python 3.12
- NVIDIA CUDA 및 BF16 지원 GPU
- 원본 실험 GPU: RTX 4070 12GB
- Git LFS, CMake, CUDA Toolkit

저장소를 복제한 다음 Git LFS 파일을 다운로드한다.

    git clone https://github.com/jun5007/AI-CASE-FILE.git
    cd AI-CASE-FILE
    git lfs pull
    cd LLMfinal

별도의 새 실행 폴더를 구성한다.

    export RUNTIME="$HOME/AI_CASE_FILE_RUNTIME"
    python3.12 reproducibility/prepare_runtime.py --runtime-root "$RUNTIME"

기존 연구 폴더와 분리된 새로운 실행 폴더를 사용한다.

환경 설치와 기반 모델 다운로드:

    bash reproducibility/setup_linux_runtime.sh "$RUNTIME"

최종 게임 실행:

    bash reproducibility/launch_final_game.sh "$RUNTIME"

브라우저 접속 주소:

    http://127.0.0.1:8785

원본 학교 서버 또는 기존 연구 폴더를 덮어쓰지 않는다.
인증 키는 독립 실행 환경에서 새로 생성한다.

실행 폴더 생성과 어댑터 배치 검증은 Windows에서 완료했다.
위 Linux 환경 설치, CUDA 빌드 및 독립 GPU 게임 실행은
아직 실제 검증하지 않았다.

## 7. 파인튜닝 재현

[QLoRA 학습 재현 상세 가이드](training/TRAINING_REPRODUCTION.md)

기반 모델 다운로드, 데이터 배치, 학습 설정,
학습 승인 기록 및 실제 학습 명령을 제공한다.
역사적 V3 학습은 `--v3-tokenized /path/to/authorized/tokenized`로 승인된 로컬 입력을 지정한다. 새로운 V3 방식 데이터는 별도 `training/v3/train_new_v3.py`를 사용한다.

Windows 사전 검증 결과:

- V1 데이터 3/3 일치, trainer preflight PASS
- V2 데이터 2/2 일치, trainer preflight PASS
- V3 데이터 2/2 일치, trainer syntax PASS
- 총 1530개 데이터 레코드

실제 GPU 재학습은 수행하지 않았다.
GPU 학습은 별도 사용 승인 및 안전 조건을 충족해야 한다.

## 8. 실제 실험 및 실행 검증

| Experiment | Observed result |
|---|---|
| V1 QLoRA | 48 optimizer steps |
| V2 QLoRA | 80 optimizer steps |
| V3 QLoRA | 250 optimizer steps |
| V1 Assistant NLL | 3.171 to 0.659 |
| Adaptive RAG Recall@3 | 0.84375 |
| Adaptive RAG MRR@3 | 0.82292 |
| Final server pytest | 434 passed, 40.68 seconds |
| Independent Windows CPU tests | 433 passed, 1 POSIX-only skip, 0 failed; 26.27 seconds |
| Independent Windows browser | Rule-based scene, evidence, three suspects, detective UI observed |
| VLM evidence analysis | 5/5 actual model execution |
| Embedding | 1024-dimensional vectors |
| Judge | Deterministic rubric and LLM review verified |

2026-12-13 학교 서버에서 실제 LLM 용의자 응답,
탐정 응답, VLM 증거 분석 및 보고서 평가를 확인했다.

VLM 실행 성공이 이미지 해석 정확도를 보장하지 않으며,
Dense Retriever 검증은 실제 게임 내 fallback 검증과 구분한다.
Multi-LoRA 혼합 비율의 최적성은 입증하지 않았다.

- [최종 실행 검증 원본](research/verified_originals/final_runtime/)
- [전체 증빙 파일 SHA-256](research/verified_originals/manifest.json)
- [기존 연구 실험 기록](research/evidence/)

## 9. 저장소 구성

    LLMfinal/
        source/
        private/
        datasets/
        models/
        training/
        research/
        reproducibility/
        presentation/
        docs/
        submission/

## 10. 검증 한계 및 제출 전 확인 사항

- V3 토큰화 데이터·매핑은 제출 트리와 공개 Git 이력에서 제외. 정확한 역사적 재현에는 승인된 원본과 기존 매핑이 필요하다.
- 교수님의 외부 데이터 직접 다운로드 방식 허용 여부 확인 필요.
- AI Hub 신청 자격과 승인 절차 때문에 비로그인 평가자가 V3 전체 학습 데이터를 즉시 내려받을 수는 없다.
- 독립 Linux 환경 설치 및 전체 GPU 실행 미검증.
- GPU 재학습 및 새 모델의 의미 품질 평가 미검증.
- 기존 PPT 시연 영상은 권리 미확인으로 공개 후보에서 대체 화면으로 교체했다. 실제 영상 재생은 이 공개본의 검증 범위가 아니다.
- 공식 기말 제출 완료 여부는 별도 확인한다.

기존 보고서 및 일부 하위 문서에는 이전 개발 단계의
미확보 상태와 역사적 실험 결과가 기록되어 있다.
현재 제출 파일의 상태는 이 문서와 최신 해시 매니페스트를 기준으로 한다.



## V3 학습 데이터 출처 및 이용 목적

- 제공처: AI Hub
- 데이터셋: 044. 페르소나 대화
- 데이터셋 ID: 71302
- 학습 데이터: 1,000개
- 검증 데이터: 200개

본 프로젝트는 대학교 LLM 기말 프로젝트의 평가 및
연구 재현을 목적으로 제작되었습니다.

공개 저장소에서는 AI Hub 원본·단순 가공본을 제공하지 않습니다.

AI Hub 원본 ZIP, 전처리된 대화 원문, 토큰화 데이터 및 복원 매핑은 제출 트리와 공개 Git 이력에 포함하지 않습니다. 공식 출처에서 각자 이용조건에 따라 확보합니다. 실제 원격 이력 정리 및 다른 자산의 권리 검토 상태는 [공개 감사 기록](docs/PUBLIC_RELEASE_AUDIT_20261215.md)에 명시합니다.

## 시스템 구조와 구현 범위

플레이어의 질문과 증거 탐색은 FastAPI 세션으로 들어간다. 규칙 코드가 사건 상태와 공개 가능한 증거를 관리하고, 검색·대화 메모리·페르소나 어댑터가 생성 모델의 답변을 보조한다. VLM의 이미지 관찰은 확정 증거와 구분하며, 보고서 판정에는 결정론적 검증과 LLM Judge를 별도로 사용한다. [모듈별 구조](docs/ARCHITECTURE.md)와 [개발 이력](docs/DEVELOPMENT_HISTORY.md)을 참고한다.

저장소에는 게임 API·UI, 증거 및 대화 정책, 검색·평가, 데이터 생성·전처리, QLoRA 학습 코드가 포함된다. 외부 기반 모델은 Qwen3-8B, Qwen3-Embedding-0.6B, Qwen3-VL-2B-Instruct이며, 기반 가중치 다운로드와 실행 조건은 [모델 안내](models/README.md) 및 [시작 가이드](GETTING_STARTED.md)에 기록했다. 주요 라이브러리는 FastAPI, PyTorch, Transformers, PEFT, BitsAndBytes다. 버전은 [실행 의존성](source/requirements.txt)과 [학습 환경](reproducibility/environment/training_requirements.txt)에 기록했다.

작성자와 AI 도구의 역할은 [작성자 기여 및 AI 도구 활용](docs/AI_USAGE_AND_CONTRIBUTIONS.md)에 통합해 기록했다.

공개 권리 확인이 되지 않은 게임 배경·인물 이미지와 발표·보고서 임베디드 이미지·영상은 이 공개 제출본에서 대체 화면으로 교체했다. 원래 실험 결과와 수치는 역사적 기록이며, 대체 화면으로 VLM 의미 품질을 재측정한 결과가 아니다. V1/V2 데이터의 생성 코드와 출처 검토 결과 및 남은 한계는 [Data Card](datasets/DATA_CARD.md)에 기록한다.

### 공식 데이터 다운로드

https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302

