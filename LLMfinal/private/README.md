# 런타임 소스와 보존된 개발 이력

> **공개 폴더 안내:** 이 디렉터리 이름의 `private`는 과거 개발 경로명이다. GitHub 저장소가 Public이므로 이 폴더의 모든 추적 파일도 누구나 열람할 수 있다. 비밀키·개인정보·AI Hub 재배포 제한 데이터는 저장하지 않는다.

## 실제 게임 진입점

실제 Linux 실행 스크립트 `reproducibility/launch_final_game.sh`는 다음 모듈을 Uvicorn으로 실행한다.

`corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py:app`

런타임 구성과 명시적 파일 의존성은 [RUNTIME_FILE_MAP.md](RUNTIME_FILE_MAP.md)를 확인한다. 이 파일만 단독 실행하는 것으로 전체 게임이 시작되는 것은 아니다.

## 폴더를 임의로 이동하지 않은 이유

현재 `reproducibility/prepare_runtime.py`는 Git에 추적된 `source/`와 `private/` 파일 전체를 새 런타임 폴더에 복사한다. 최종 진입점은 여러 버전의 게임 모듈과 VLM transport/worker를 import하고, 일부 파일은 고정된 상대 경로와 모듈 검색 경로를 사용한다.

따라서 파일명에 `backup`, `before`, 날짜 또는 버전 표기가 있다고 해서 의존성이 없다고 단정할 수 없다. 실행 의존성 전체를 확인하지 않고 파일을 이동·삭제하면 재현 스크립트와 게임 실행이 깨질 수 있다.

## 현재 분류 원칙

- **실행 경로:** `launch_final_game.sh`, `prepare_runtime.py` 및 [런타임 파일 구성표](RUNTIME_FILE_MAP.md)에 명시된 진입점·worker·어댑터 경로.
- **학습 재현:** `persona_sft_v2/`, `persona_sft_v3/`, `corpus_expansion_v3/` 아래의 데이터 준비·학습·평가 코드. 게임 추론에 모두 필요한 파일은 아니지만 연구 이력과 재학습 경로에 속한다.
- **개발 이력 후보:** `*_backup_*`, `*_before_*`, 구형 `v3_game_*` 및 이전 통합 앱. 이름만으로 미사용을 확정하지 않았으며, import·동적 경로 확인 전까지 원래 위치에 보존한다.

현재 디렉터리의 152개 Python 파일을 전부 최종 실행 코드라고 해석하면 안 된다. 반대로 전체가 불필요한 백업이라고 보아서도 안 된다.

2026-12-27에 `reproducibility/trace_private_imports.py`로 import와 문자열로 적힌 파일 이름을 따라가 보니, 최종 진입점과 VLM worker 3개에서 닿는 파일은 103개였다. 나머지 49개는 학습·데이터 준비·평가 코드 34개와 이전 버전·백업·점검용 15개다. 정적 검사라 실행 중에 만들어지는 경로는 찾지 못하므로 파일은 옮기지 않았다.

**이번 정리에서는 실행 파일을 이동하거나 삭제하지 않았다.** 먼저 실제 import/동적 경로 의존성을 확인해야 하므로, 현 단계의 분류는 안내 문서 수준이다. 전체 파일을 안전하게 분리하려면 의존성 폐쇄를 검증한 뒤 런타임 복사 스크립트와 함께 변경하고 CPU/GPU 실행 검사를 다시 해야 한다.

실행 안내는 [GETTING_STARTED.md](../GETTING_STARTED.md)를 따른다.
