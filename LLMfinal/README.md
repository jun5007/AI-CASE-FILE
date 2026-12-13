# AI CASE FILE — LLM 기말 프로젝트

LLM·VLM·RAG 기반 한국어 대화형 추리 게임 연구 프로젝트.

- 최종 시스템: V4-R4-Final-Recovery-V1
- 제출 자료 갱신일: 2026-12-13
- 지정 제출 폴더: LLMfinal
- 비공개 교수님 채점 및 연구 검토용

## 1. 주요 제출 자료

- [고화질 최종 발표자료 PPTX](presentation/AI_CASE_FILE_Final_Presentation.pptx)
- [경량 발표자료 PPTX](presentation/AI_CASE_FILE_Final_Presentation_compact.pptx)
- [연구보고서 PDF](docs/report/AI_CASE_FILE_Final_Report.pdf)
- [연구보고서 Word](docs/report/AI_CASE_FILE_Final_Report.docx)
- [게임 소스코드](source/)
- [최종 런타임 코드](private/)
- [학습 데이터](datasets/)
- [실제 학습 코드](training/)
- [학습 모델](models/)
- [실제 연구 증빙](research/verified_originals/)
- [재현 스크립트](reproducibility/)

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

V3 학습 데이터의 출처이다.
원본 ZIP, 가공 데이터 및 토큰화 데이터는 로컬에 보존한다.

전처리 및 토큰화 복원 스크립트는 저장소에 포함한다.
원래 데이터 선택 및 예제 ID를 복원하는 매핑 파일 2개는
이용 및 공유 권한 확인 전까지 등록을 보류한다.

2026-12-13 Windows 환경에서 원본 데이터로부터
전체/fast 가공 데이터 및 토큰화 데이터 총 6개 파일의
SHA-256 일치를 검증했다.

이는 로컬에 보존된 매핑 파일을 사용한 검증이며,
현재 GitHub 자료만으로 V3 전체 재현이 가능하다는 뜻은 아니다.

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

- V3 외부 데이터 및 매핑 파일의 공유 권한 확인 필요.
- 교수님의 외부 데이터 직접 다운로드 방식 허용 여부 확인 필요.
- 비공개 GitHub 저장소에 대한 교수님 열람 권한 확인 필요.
- 독립 Linux 환경 설치 및 전체 GPU 실행 미검증.
- GPU 재학습 및 새 모델의 의미 품질 평가 미검증.
- 기존 PPT 시연 영상의 실제 PowerPoint 재생 미검증.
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

상업적 이용이나 일반 대중에 대한 공개를 목적으로
하지 않으며, 비공개 GitHub 저장소를 사용합니다.

AI Hub 원본 ZIP 및 전처리된 대화 원문은 등록하지 않습니다.
토큰화 데이터와 복원 매핑 파일은 AI Hub 이용정책에서
허용하는 범위 내에서 제공합니다.

### 공식 데이터 다운로드

https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302

