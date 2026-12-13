# Model Card — AI CASE FILE Persona Adapters

## Current submission status (2026-12-13)

Original V1/V2/V3 trained adapters and GGUF files
are included through Git LFS.
Original artifact integrity was verified.
Independent GPU retraining remains unverified.

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


## 목적
가상 추리 게임의 한국어 인물 역할 대화를 개선하는 QLoRA 연구. 일반 질의응답, 실제 수사 판단 및 범죄자 특정 용도로 검증하지 않았다.

| 항목 | V1 | V2 R1 | V3 fast |
|---|---:|---:|---:|
| 학습 샘플 | 96 | 159 | 1,000 |
| Epoch | 2 | 2 | 1 |
| Optimizer steps | 48 | 80 | 250 |
| 최대 길이(학습 설정) | 512 | 640 | 384 |
| Training loss | 1.141539 | 1.313831 | 2.036344 |

공통 Base Qwen3-8B(고정 revision), NF4 4-bit, double quantization, BF16, LoRA rank 8/alpha 16/dropout 0.05, batch 1/gradient accumulation 4, 학습률 1e-4, paged_adamw_8bit, seed 42. 각 실험은 별도 초기화이며 서로 다른 데이터의 손실은 직접 비교하지 않는다. 학습 기록은 완료되었지만 전체 평가와 GPU 재학습은 미완료이다.

## 서비스 적용과 제한
V4-R4 최종 복구는 V2/V3 혼합 0.7/0.3과 Compact Actor, 메모리, 검색 및 지식 경계 제어를 포함한다. 혼합 비율 실험은 [원본 집계](../research/evidence/multi_lora.json)를 참조한다. 사람 평가로 최적임을 입증하지 않았고, 생성 모델은 사실 오류·역할 이탈·환각 가능성이 남는다. 자동 테스트 통과는 의미 정확도 보증이 아니다.

[데이터 카드](../datasets/DATA_CARD.md) · [실제 학습 설정·어댑터 해시](../reproducibility/expected_metrics.json) · [실험 결과](../docs/EXPERIMENTS.md)
