# 시작하기 — 검토용 소스

이 저장소는 현재 **비공개 연구 검토본**이다. 자체 제작 사건 JSON 5개와 원본 이미지 5개는 등록되어 있으나, 토큰화 데이터·V3 가공 데이터·모델 가중치 및 일부 검증 리소스가 누락되어 완성된 게임을 즉시 실행할 수 있는 배포본이 아니다.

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
