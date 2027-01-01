# 실행 경로 및 보존 구조 / Repository entry points

**현재 검토 기준은 LLMfinal/** 입니다. 기존 루트 폴더는 과거 자료 보존용으로 유지합니다.

| 목적 / Purpose | 경로 / Canonical path |
|---|---|
| 교수님 검토 / Submission | [LLMfinal](LLMfinal/) |
| 실행 / Run | [Getting started](LLMfinal/GETTING_STARTED.md) |
| 소스 및 테스트 / Source and tests | [LLMfinal/source](LLMfinal/source/) |
| 제출 검증 / Integrity | [LLMfinal/reproducibility](LLMfinal/reproducibility/) |
| GPU 재현 / GPU reproduction | [Training guide](LLMfinal/training/TRAINING_REPRODUCTION.md) |

Main snapshot 2027-01-01: 171 relative paths appear in both root and LLMfinal; 152 pairs have identical Git blob IDs and 19 differ. These are path-level duplicates, not proof that the folders are interchangeable. Git already deduplicates identical blobs. The CI executes metadata checks from LLMfinal and CPU tests from LLMfinal/source. Make further runtime changes there; do not silently synchronize or delete historical copies. Before any future consolidation, check references, import paths, submission integrity and release provenance.

루트와 LLMfinal의 동일 상대경로 171쌍 중 152쌍은 내용이 같고 19쌍은 다릅니다. 일괄 삭제나 복사는 하지 않았습니다. 실제 GPU 검증은 별도이며 CPU 데모로 대체하지 않습니다.
