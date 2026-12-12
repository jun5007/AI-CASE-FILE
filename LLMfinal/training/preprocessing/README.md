# 원본 데이터 생성 및 전처리 코드 발췌

2026-12-09 source snapshot에서 직접 추출한 8개 스크립트이며 바이트를 변경하지 않았다. [원본 SHA-256 및 V2 후보 생성 확인](source_manifest.json).

## V1 (검수 전 후보 재현 성공)
저장소 루트에서 다음 명령을 별도 임시 디렉터리에 실행한다. 기존 파일을 덮어쓸 수 있으므로 비어 있는 폴더를 사용한다.

```bash
mkdir -p /tmp/ai-case-v1-candidates
SFT_DIR=/tmp/ai-case-v1-candidates python training/preprocessing/v1/build_dataset.py
python reproducibility/verify_dataset.py v1_initial_candidate --directory /tmp/ai-case-v1-candidates
```

원본 `prepare_tokens_8b.py`는 `SFT_DIR/reviewed_v1`의 최종 검수본과 Qwen3-8B 고정 스냅샷, TRL의 `qwen3_training.jinja`가 필요하다. 검수본 없이 실행하지 않는다.

## V2 (초기 후보만 재생성 확인)
`v2/dataset`의 seed 확장, scenario, multiturn 스크립트는 별도 임시 복사본에서 실행 확인했다. 최종 `build_training_messages.py`, `prepare_split_v1.py`는 중간 검수 원문과 동결 평가 파일의 고정 해시를 요구한다. 해당 원문은 백업에 없으며, 실제 사건 식별자를 포함한 후보 감사 스크립트 등은 제외했다. 전체 V2 파이프라인 실행 성공으로 해석하지 않는다.

## V3
원본 AI Hub 가공 및 R1 토큰화 구현 전체는 현재 검토한 백업에 없다. [토큰화 기록](../../datasets/manifests/v3_tokenization_summary.json), [학습 코드](../v3/train_v3_fast.py), [공식 데이터 출처](../../docs/DATASET.md)를 보존했다. 새로 작성한 추정 전처리로 원본을 대체하지 않는다.

## 최종 검수본 회수 (2026-12-12)

[V1 검수본](../../datasets/v1_reviewed)과 [V2 검수본](../../datasets/v2_reviewed)을 등록했다. 원격 JSONL 5개 해시 및 행 수 5/5 일치. V1은 SFT_DIR/reviewed_v1 경로로 별도 복사하여 토큰화 입력을 준비할 수 있다. V2 최종 중간 자료 및 토큰화 구현 전체, V3 전체 전처리는 추가 확인이 필요하다. 새 토큰화 실행은 미검증이다.
