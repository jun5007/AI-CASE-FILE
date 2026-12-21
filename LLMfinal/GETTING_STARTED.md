# 시작하기 — AI CASE FILE 최종 제출본

이 문서는 **파일 확인, CPU 규칙 기반 체험, 실제 LLM·RAG·VLM 게임 실행, 모델 재학습**을 구분한다. 목적에 맞는 단계만 수행하면 된다.

- [전체 제출 안내](README.md)
- [최종 결과보고서 Word](docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx)
- [최종 발표자료 48장](presentation/AI_CASE_FILE_최종.pptx)
- [모델 파일·용량 안내](models/README.md)
- [학습 재현 가이드](training/TRAINING_REPRODUCTION.md)
- [런타임 파일 구성표](private/RUNTIME_FILE_MAP.md)

## 1. GitHub 자료만 열람

보고서와 PPT는 GitHub에서 바로 열 수 있다. Python, GPU, 기반 모델은 필요하지 않다.

## 2. 제출 파일과 기록 점검

저장소 루트에서 실행한다.

```bash
python LLMfinal/reproducibility/check_submission.py --metadata-only
```

이 명령은 필수 파일, Python 문법, Markdown 내부 링크, 데이터 매니페스트, 기록된 실험 지표, Git LFS 포인터, Word/PPT 파일 구조를 확인한다. `--metadata-only`는 실제 LFS 가중치 바이트를 다운로드하거나 검사하지 않는다.

실제 LFS 가중치 파일까지 해시 검사하려면 먼저 `git lfs pull`을 실행하고 `--metadata-only` 없이 검사한다.

## 3. CPU 규칙 기반 게임 체험

**필요:** Git, Python 3.12, 패키지 설치를 위한 인터넷 연결.

**필요하지 않음:** NVIDIA GPU, Qwen 기반 모델, API 키, AI Hub 원본 학습 데이터.

Windows PowerShell:

```powershell
py -3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$env:USERPROFILE\AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

Linux:

```bash
python3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$HOME/AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

새 작업 폴더와 가상환경을 만든 뒤 전체 소스 테스트를 실행하고, 규칙 기반 데모 서버를 시작한다. 브라우저에서 `http://127.0.0.1:8000`에 접속한다. 종료는 Ctrl+C다.

이 모드는 **실제 LLM/VLM 추론이 아닌 규칙 기반 체험**이다. Qwen 모델이 설치되지 않아도 실행할 수 있지만, AI 모델의 자유 생성·임베딩 검색·이미지 추론을 보여주는 것은 아니다. 기존 폴더를 덮어쓰지 않도록 새로운 작업 폴더를 지정한다.

소스 테스트만 직접 실행하려면:

```bash
cd LLMfinal/source
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
```

## 4. 실제 LLM·RAG·VLM 게임 실행 (Linux NVIDIA GPU)

**기준 환경:** Ubuntu 24.04, Python 3.12, CUDA 12.8 도구체인, CMake, C++ 컴파일러, Git LFS, curl, ss. 원래 실험 환경은 RTX 4070 12GB였다. 이는 기록된 환경이지 모든 GPU에서 동작을 보장하는 최소 사양은 아니다. VLM 작업 코드는 추론 전에 GPU 여유 메모리 6GiB 이상을 요구한다.

### 설치 및 실행

저장소 루트에서:

```bash
git clone https://github.com/jun5007/AI-CASE-FILE.git
cd AI-CASE-FILE
git lfs pull
cd LLMfinal

export RUNTIME="$HOME/AI_CASE_FILE_RUNTIME"
python3.12 reproducibility/prepare_runtime.py --runtime-root "$RUNTIME"
bash reproducibility/setup_linux_runtime.sh "$RUNTIME"
bash reproducibility/launch_final_game.sh "$RUNTIME"
```

브라우저에서 `http://127.0.0.1:8785`에 접속한다. 실행 로그는 런타임 폴더의 `runtime_logs/`에 기록된다. Ctrl+C로 종료한다. 기존 연구 폴더가 아닌 **새 런타임 폴더**를 사용한다.

### 실제 추론에 필요한 기반 모델

| 모델 | 용도 | 고정 파일 크기 |
|---|---|---:|
| Qwen3-8B Q4_K_M GGUF | 용의자 대화 생성 | 5,027,783,488 bytes (약 5.03 GB) |
| Qwen3-Embedding-0.6B Q8_0 GGUF | Dense RAG 검색 | 639,150,592 bytes (약 0.64 GB) |
| Qwen3-VL-2B-Instruct safetensors | 이미지 관찰 | 4,255,140,312 bytes (약 4.26 GB) |
| **합계** | 모델 가중치 3개 | **9,922,074,392 bytes (약 9.92 GB)** |

위 크기는 다운로드 스크립트에 고정된 모델 파일 기준이다. 토크나이저·설정 파일, Python 환경, llama.cpp 빌드 파일, 캐시 및 여유 공간은 별도다.

`git lfs pull`은 V1/V2/V3 학습 어댑터 파일 6개(PEFT safetensors 3개와 GGUF 변환본 3개, 합계 약 393 MB)를 받는다. **기반 모델 3개는 Git LFS에 포함되지 않으며**, `setup_linux_runtime.sh`가 고정 리비전의 모델을 별도로 다운로드하고 SHA-256을 확인한다.

실제 게임 실행에는 기존 학습 어댑터를 사용하므로 재학습은 필요하지 않다. 기반 모델 다운로드와 설치를 완료해야 실제 AI 추론 경로를 사용할 수 있다.

### 실제 게임 실행과 재현 한계

### 최종 게임 수용 테스트

실제 GPU 스모크 테스트를 통과한 다음에는 [최종 게임 런타임 수용 체크리스트](docs/FINAL_GAME_RUNTIME_ACCEPTANCE_20261221.md)를 따라 세션 생성, 증거 조사, 장면 관찰, OCR, 대화/RAG, 보고서·판정, 동시성, 종료까지 확인한다. GPU 스모크 테스트와 전체 게임 플레이 검증은 서로 다른 단계다.


위 실행 경로는 스크립트와 파일 준비 절차가 제공되어 있지만, 독립 Linux GPU 환경에서 전체 게임을 처음부터 설치하고 플레이하는 검증은 아직 완료되지 않았다. 실제 추론 및 기능 동작은 실행 환경에서 별도로 확인해야 한다.

## 5. 모델 재학습 (게임 실행과 별도)

QLoRA 재학습에는 추론용 Q4 GGUF가 아니라 **전체 Qwen3-8B safetensors 기반 모델**이 필요하다. 고정 다운로드 스크립트에 기록된 5개 가중치 shard 합계는 약 16.38 GB이며, 메타데이터·학습 데이터·체크포인트 저장 공간은 별도다. 전용 GPU, CUDA 환경, 승인된 학습 데이터와 학습 재현 가이드의 사전 점검이 필요하다.

V3의 역사적 학습 입력인 AI Hub 원본·가공 대화·토큰화 파일·복원 매핑은 이용 승인과 재배포 조건 때문에 공개 저장소에 포함하지 않았다. 따라서 승인된 원본 및 기존 매핑 없이 과거 V3 학습 데이터 선택을 그대로 재현할 수 없다. 다만 이미 학습된 V3 어댑터로 **게임을 추론 실행하는 데 AI Hub 원본 학습 데이터는 필요하지 않다.**

상세 절차와 확인되지 않은 항목은 [QLoRA 학습 재현 가이드](training/TRAINING_REPRODUCTION.md)를 따른다.

## 6. 공개 폴더와 런타임 코드

`private/`는 과거 개발 경로 이름이며 GitHub에서 비공개 처리되는 폴더가 아니다. 현재 런타임 진입점과 명시적 파일 의존성은 [런타임 파일 구성표](private/RUNTIME_FILE_MAP.md)에 정리했다. 과거 버전 파일을 임의로 삭제하거나 이동하지 않은 이유도 해당 문서에 설명되어 있다.
