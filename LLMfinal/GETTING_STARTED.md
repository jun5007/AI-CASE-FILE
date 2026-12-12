# 시작하기 — 검토용 소스

이 저장소는 현재 **비공개 연구 검토본**이다. 원본 사건과 모델 가중치를 포함하지 않으므로 완성된 게임을 즉시 실행할 수 있는 배포본이 아니다.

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

브라우저에서 `http://127.0.0.1:8000/api/health` 확인. 외부 API 호출은 기본적으로 꺼져 있다. 기존 사건 리소스가 없으면 사건 목록은 비어 있으며 전체 게임 플레이를 재현할 수 없다. 원본 버전 고정 requirements는 보존했으나 신규 설치 자체를 다시 검증하지 않았다.

## 현재 재검증 (2026-12-11)

- 기존 작업 환경 (FastAPI 0.128.2, Pydantic 2.13.5, httpx 0.28.1, pytest 9.0.2)에서 TestClient `/api/health` HTTP 200, status=ok 확인.
- `python -m pytest -q source/tests/test_environment_loading.py source/tests/test_provider_contracts.py`: 8 통과, 3 실패. 세 실패는 원본 `ai-lab-secret` 사건 파일 제외에 따른 KeyError였다. 전체 테스트 통과로 해석하지 않는다.
- GPU 재학습, 실제 VLM, 최신 런타임 실행, 신규 설치 환경은 재검증하지 않았다.

[개발 환경](docs/DEVELOPMENT_ENVIRONMENT.md) · [학습 안내](training/README.md) · [연구 증빙](research/README.md)
