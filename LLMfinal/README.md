# AI CASE FILE — LLM 기말 프로젝트

LLM·VLM·RAG 기반 한국어 대화형 추리 게임 연구 프로젝트.

- 최종 시스템: V4-R4-Final-Recovery-V1
- 제출 자료 갱신일: 2026-12-14
- 지정 제출 폴더: LLMfinal
- 공개 제출본. 제한 데이터·학번·출처 미확인 시각 자료의 Git 이력 정리를 2026-12-15 원격 `main`에 반영했다. V3 데이터 접근과 전체 학습 재현은 아래 한계를 따른다.

## 1. 주요 제출 자료

**[최신 결과보고서 (2026-12-14)](docs/report/README.md)** — 학교 서버 실제 모델 실행과 12월 14일 독립 Windows CPU 검증을 구분한 최신 보고서. [Markdown 본문](docs/report/FINAL_REPORT_20261214.md).

![기존 게임의 실제 현장 화면](docs/images/02_scene.png)

*발표에 사용한 Ultimate 버전 화면이며, 최신 버전 신규 촬영은 아니다.*

GPU 없이 파일·기록을 점검하려면 저장소 루트에서 `python LLMfinal/reproducibility/check_submission.py --metadata-only`를 실행한다. 이 검사는 실제 게임 실행이나 GPU 재학습이 아니다.

처음 검토하는 경우 [시작 가이드](GETTING_STARTED.md)를 먼저 참고한다.
게임 실행은 이미 학습한 모델을 사용하며, 재학습은 별도 선택 사항이다.

- [고화질 최종 발표자료 PPTX](presentation/AI_CASE_FILE_Final_Presentation.pptx)
- [경량 발표자료 PPTX](presentation/AI_CASE_FILE_Final_Presentation_compact.pptx)
- [기존 연구보고서 PDF (12월 11일)](docs/report/AI_CASE_FILE_Final_Report.pdf)
- [기존 연구보고서 Word (12월 11일)](docs/report/AI_CASE_FILE_Final_Report.docx)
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

작성자는 프로젝트 주제와 서비스 방향을 정하고, 데이터 활용 및 모델 학습 전략, 시스템 요구사항을 결정했다. AI 도구와 함께 코드 개발·개선을 진행하고 실험 결과와 개선 방향을 검토했으며, 최종 결과물과 제출 자료를 구성했다. 저장소에는 게임 API·UI, 증거 및 대화 정책, 검색·평가, 데이터 생성·전처리, QLoRA 학습 코드가 포함된다. 이는 작성자가 모든 코드를 직접 작성했다는 뜻이 아니다. 외부 기반 모델은 Qwen3-8B, Qwen3-Embedding-0.6B, Qwen3-VL-2B-Instruct이고 주요 라이브러리는 FastAPI, PyTorch, Transformers, PEFT, BitsAndBytes다. 버전은 [실행 의존성](source/requirements.txt)과 [학습 환경](reproducibility/environment/training_requirements.txt)에 기록했다.

AI 도구를 활용한 공동 개발 방식이다. 작성자 진술에 따르면 ChatGPT는 프로젝트 기획, 기술 조사, 모델링 전략 검토, 문제 해결 및 보고서 작성을 보조했다. Codex는 코드 구현, 디버깅, 데이터 전처리, 모델 학습·평가 코드 개발, GitHub 관리와 문서 작성을 보조했다. 개별 파일의 사람·도구별 기여율은 커밋 기록만으로 산정할 수 없다. 게임의 실제 AI 모델 사용 기록은 위 연구 실험 기록과 구분한다.

공개 권리 확인이 되지 않은 게임 배경·인물 이미지와 발표·보고서 임베디드 이미지·영상은 이 공개 제출본에서 대체 화면으로 교체했다. 원래 실험 결과와 수치는 역사적 기록이며, 대체 화면으로 VLM 의미 품질을 재측정한 결과가 아니다. V1/V2 데이터의 생성 코드와 출처 검토 결과 및 남은 한계는 [Data Card](datasets/DATA_CARD.md)에 기록한다.

### 공식 데이터 다운로드

https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302

