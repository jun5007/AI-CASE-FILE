# 개발 환경과 재현성

원본 2026-12-09 런타임 수집 기록: [environment.json](../research/evidence/environment.json).

| 구분 | 기록된 환경 |
|---|---|
| GPU | NVIDIA RTX 4070, 12,282 MiB |
| OS | Linux x86_64 |
| Python | 3.12.3 |
| 서버 | FastAPI 0.163.1 / Uvicorn 0.54.0 / Pydantic 2.10.3 |
| 학습 | torch 2.9.1+cu128 / transformers 5.24.1 / peft 0.22.0 |
| 양자화 | bitsandbytes 0.50.2 / accelerate 1.16.0 |
| Base | Qwen3-8B, 고정 모델 스냅샷 |

학습 환경과 서버 환경을 분리했다. `source/requirements*.txt`는 원본 의존성 기록이며 환경 수집 로그와 버전 차이가 있다. 전체 재설치 검증은 아직 수행하지 않았다.

## 재현 절차 및 제한

1. 기본 API: [GETTING_STARTED.md](../GETTING_STARTED.md).
2. 모델 학습: [training/README.md](../training/README.md).
3. 실제 원본 평가 로그의 비민감 필드: [research/evidence](../research/evidence).
4. 최신 런타임: [선별 코드](../research/runtime_components). 원본 런타임의 일부이며 필요한 나머지 모듈·모델·사건 리소스 없이는 실행할 수 없다.

전체 배포 패키지, 원본 사건·대화, 학교 서버 설정, 모델 가중치는 포함하지 않는다. 데이터 및 모델 재배포 권리 확인 전에는 GitHub Releases에 배포하지 않는다.
