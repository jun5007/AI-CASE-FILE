# 시작하기 — AI CASE FILE 최종 제출본

2026-12-16 기준으로 문서·검사기 안내를 갱신했다. 최신 제출 자료는 LLMfinal/을 기준으로 검토한다.
[전체 제출 안내](README.md) · [최종 발표자료](presentation/AI_CASE_FILE_최종.pptx) · [학습 재현 가이드](training/TRAINING_REPRODUCTION.md)

## 1. 무엇을 먼저 확인할까?

- 게임 소스: `source/`, 최종 런타임: `private/`
- 실제 학습 데이터: `datasets/`, V1/V2/V3 학습 모델: `models/` (Git LFS)
- 실험 원본 증빙: `research/verified_originals/`
- 최신 발표자료: 48장 단일 최종본 (presentation/AI_CASE_FILE_최종.pptx)

AI Hub 원본 ZIP, 전처리된 대화, V3 토큰화 데이터와 매핑은 최신 트리에 포함하지 않는다. 공식 다운로드 링크 및 코드만 제공한다. 이미 학습한 모델로 게임을 실행할 때는 이 외부 학습 데이터가 필요하지 않다.

## GPU 없이 먼저 점검하기

Git으로 복제한 저장소에서 Python 3.9 이상을 사용한다. 저장소 루트에서는 다음 명령을 실행한다.

```bash
python LLMfinal/reproducibility/check_submission.py --metadata-only
```

`LLMfinal` 폴더 안이라면 `python reproducibility/check_submission.py --metadata-only`를 사용한다. 모델의 Git LFS 포인터·해시 매니페스트, 필수 소스·문법, 등록된 V1/V2 입력, 보존된 RAG 원시 순위에서 재계산한 지표, JUnit 기록, PPT 구조를 점검한다. `--metadata-only` 없이 실행하면 실제 모델 파일 바이트를 검사하므로 Git LFS 다운로드가 필요하다. V3 역사적 입력은 기본 검사에서 제외하며, 승인된 외부 로컬 토큰화 경로를 이용해 별도로 검증한다.

`SUBMISSION_FILE_CHECK: PASS`는 위 파일 및 기록 확인의 성공이며, 새 게임 실행이나 GPU 학습, 내용 품질 및 미디어 재생 검증을 의미하지 않는다. 12월 14일 Windows 로컬 저장소에서 당시 검사기와 보존 실험 재계산을 실행하여 종료 코드 0 및 Git LFS fsck 통과를 확인했다. 이는 당시 커밋 5271c6a의 과거 결과이며, 2026-12-16 저장소 정리 후의 검사 결과를 의미하지 않는다. 현재 커밋을 받은 뒤 제출 검사기를 다시 실행한다.

## CPU 전용 체험 및 독립 환경 검사 (Windows/Linux)

저장소 루트에서 Python 3.12를 이용한다. Git과 패키지 설치를 위한 인터넷 연결이 필요하다. GPU, API 키, 기반 모델 및 외부 학습 데이터는 필요하지 않다.

Windows PowerShell:

```powershell
py -3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$env:USERPROFILE\AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

`py` 실행기가 없는 Anaconda 환경에서는 다음을 사용할 수 있다(이미 생성한 환경이면 첫 명령 생략).

```powershell
conda create -n ai_case_review312 python=3.12 pip -y
$work = Join-Path $env:USERPROFILE ("AI_CASE_FILE_CPU_REVIEW_" + (Get-Date -Format yyyyMMdd_HHmmss))
conda run --no-capture-output -n ai_case_review312 python LLMfinal/reproducibility/run_cpu_review.py --work-dir "$work" --mode both --full
```

Linux:

```bash
python3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$HOME/AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

새 디렉터리에 현재 커밋을 별도 복제하고 새로운 가상환경을 설치한다. `--full`을 생략하면 기존 end-to-end 규칙 기반 시험만 실행한다. 성공 후 http://127.0.0.1:8000 에서 규칙 기반 게임을 체험할 수 있다(Ctrl+C 종료). `--mode test`는 테스트만, `--mode demo`는 체험만 수행한다. 이미 존재하는 폴더를 덮어쓰지 않는다.

이 체험은 실제 LLM/VLM 추론을 하지 않는 기본 게임이며, 메타데이터 사진 설명을 사용한다. 2026-12-14 독립 Windows Python 3.12.16 환경에서 설치 및 pip check 성공, 최초 전체 시험 433 통과 / 1 실패(27.62초). 실패한 POSIX 파일 권한 검사는 Windows ACL과 동일하지 않아 POSIX 전용으로 수정했다. 수정 후 새 복제본 및 새 가상환경에서 433 통과 / 1 제외 / 0 실패(26.27초), 종료 코드 0을 확인했다. 동일 복제본에서 Uvicorn 시작 및 브라우저 현장 조사, 증거 확대, 용의자 3명 심문, 탐정 대화와 힌트 표시를 실제 확인했다. 규칙 기반 답변 및 metadata 모드이며 최종 판정의 수동 실행은 확인하지 않았다. [검증 결과 요약](research/windows_cpu_review_20261214.json). Windows ACL 보안은 미검증이며 CPU 체험에서는 영구 세션 저장을 비활성화한다. GPU 최종 버전과 별개로 검증한다.

## 2. 최종 게임 실행 (Linux GPU)

원래 실험 환경: Ubuntu 24.04.3, Python 3.12.3, RTX 4070 12GB. CUDA Toolkit, CMake, C++ 컴파일러, Git LFS, curl, ss 등 시스템 도구가 필요하다. 새 실행 폴더와 모델 다운로드를 위한 충분한 저장 공간이 필요하다.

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

브라우저에서 http://127.0.0.1:8785 접속. Ctrl+C로 종료.
기존 연구 폴더를 덮어쓰지 않는다. GPU 재학습은 게임 실행의 전제 조건이 아니다.

위 설치·실행 경로는 재현용으로 구성했으나 독립 Linux GPU 환경에서 전체 실행을 검증하지 않았다. 시작 실패 시 실행 폴더의 `runtime_logs/`를 확인한다.

## 3. 최신 검증 결과

- 2026-12-13 학교 서버: source/tests pytest 434개 통과 (40.68초)
- 실제 LLM 응답, VLM 증거 이미지 5개 실행, 임베딩, Judge 검증
- Windows: 독립 실행 폴더 준비 및 어댑터 배치, V3 데이터 복원 SHA-256 6/6 일치
- 신규 Linux 설치·전체 GPU 게임 실행 및 GPU 재학습은 미검증

[실제 학교 서버 검증 증빙](research/verified_originals/final_runtime/) 참고. 과거 복원 사본의 실패 수치와 학교 서버 최신 결과는 서로 다른 환경 및 검사 범위이며, 동일 테스트의 재실행 결과로 해석하지 않는다.

## 4. 이전 시작 가이드 (역사적 기록)

아래는 12월 11~12일 복원 과정의 기록이다. 당시 누락 상태 및 실패 결과는 최신 제출 자료의 상태를 나타내지 않는다. 규칙 기반 MVP와 최종 V4 게임을 구분한다.

# 시작하기 — 검토용 소스

이 단락은 과거 **비공개 연구 검토본** 단계의 기록이다. 현재 공개 후보에는 사건 JSON과 권리 안전 대체 이미지, V1/V2 토큰화 데이터, LFS 모델 어댑터가 포함된다. V3 가공 데이터와 기반 모델 가중치는 별도 승인·다운로드가 필요하며, 대체 이미지로 원래 VLM 결과를 재현할 수는 없다.

## 기본 API 점검 (규칙 기반 MVP)

Python 3.12 환경에서 저장소 루트 기준:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r source/requirements-dev.txt
cd source
python -m uvicorn ai_case_file.main:app --app-dir src --host 127.0.0.1 --port 8000
```

브라우저에서 `http://127.0.0.1:8000/api/health` 확인. 외부 API 호출은 기본적으로 꺼져 있다. 사건 파일의 배치 및 참조 경로는 제출 점검 문서의 복원 절차를 따른다. 최신 전체 게임 플레이는 아직 검증되지 않았다. 원본 버전 고정 requirements는 보존했으나 신규 설치 자체를 다시 검증하지 않았다.

## 이전 검증 (2026-12-11)

- 기존 작업 환경 (FastAPI 0.128.2, Pydantic 2.13.5, httpx 0.28.1, pytest 9.0.2)에서 TestClient `/api/health` HTTP 200, status=ok 확인.
- `python -m pytest -q source/tests/test_environment_loading.py source/tests/test_provider_contracts.py`: 8 통과, 3 실패. 세 실패는 원본 `ai-lab-secret` 사건 파일 제외에 따른 KeyError였다. 전체 테스트 통과로 해석하지 않는다.
- GPU 재학습, 실제 VLM, 최신 런타임 실행, 신규 설치 환경은 재검증하지 않았다.

[개발 환경](docs/DEVELOPMENT_ENVIRONMENT.md) · [학습 안내](training/README.md) · [연구 증빙](research/README.md)

## 최신 복원 검증 기록 (2026-12-12)

원본 소스 ZIP, 자체 제작 사건 데이터 및 이미지 복원 사본의 이전 결과는 394/429 통과, 35 실패였다. [벤치마크 7개](source/benchmarks)를 복원한 후 같은 테스트 명령을 다시 실행했다. 2026-12-12: 11월 26일 백업의 원본 벤치마크 JSON 7개 복원 후 임시 복원 사본에서 전체 pytest 429개 재실행 결과 427 통과 / 2 실패(28.16초). 이전 실패 중 벤치마크 누락 관련 33개는 별도 재실행에서도 모두 통과(13.30초). 남은 실패 원인은 원본 파일 2개 누락이며 전체 최신 LLM 게임 실행 및 GPU 재학습 성공을 의미하지 않는다. [복원 절차 및 누락 목록](submission/README.md) 참고.
