# Source package — deterministic game core and CPU review app

이 폴더에는 AI CASE FILE의 공개 가능한 Python 게임 코어, FastAPI API, 웹 UI, 테스트와 단계별 평가 코드가 들어 있다.

## 이 폴더의 범위

- 규칙 기반 사건 엔진과 증거 공개·인용 검증
- FastAPI API와 브라우저 UI
- LLM/VLM provider 계약, mock provider 및 선택형 실험 어댑터
- RAG·메모리·평가·회귀 테스트
- 개발 단계별 실험 스크립트와 결과 JSON

**중요:** 이 폴더만 실행한다고 최종 V4 LLM/VLM 게임 전체가 실행되는 것은 아니다. CPU 체험은 규칙 기반 경로이며 실제 Qwen 추론을 수행하지 않는다. 최종 런타임 통합과 모델 준비는 상위 폴더의 실행 스크립트가 관리한다.

## 권장 진입점

- [최종 제출 안내](../README.md)
- [CPU 체험 및 실제 GPU 실행](../GETTING_STARTED.md)
- [재현성·파일 검사](../reproducibility/README.md)
- [최종 런타임 폴더 안내](../private/README.md)

과거 단계의 문서와 파일은 개발 이력 보존을 위해 남아 있을 수 있다. 이 README는 현재 실행 절차의 기준 문서가 아니며, 존재하지 않는 과거 worklog 링크를 나열하지 않는다.
