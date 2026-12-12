# 학습 및 평가 기록

## QLoRA

| 버전 | 학습 예제 | steps | epoch | max sequence | train loss |
|---|---:|---:|---:|---:|---:|
| V1 | 96 | 48 | 2 | 512 | 1.14154 |
| V2 R1 | 159 | 80 | 2 | 640 | 1.31383 |
| V3 fast | 1,000 | 250 | 1 | 384 | 2.03634 |

공통: Qwen3-8B, rank 8, alpha 16, dropout 0.05, batch 1, gradient accumulation 4, learning rate 0.0001, seed 42, double quantization, trainable parameters 21,823,488. 각 버전의 데이터와 학습 설정이 달라 train loss는 순위 지표가 아니다. V2/V3는 base에서 새 LoRA를 초기화한 별도 학습이며 연속학습으로 표현하지 않는다.

V1 동결 비교: assistant NLL 3.17099→0.65851; perplexity 23.8311→1.93191; ROUGE-L F1 0.10387→0.26424; 평균 생성 시간 1.44419→0.94247초; 생성 토큰 69.125→22.1667. 의미 검토 pending.

V2 3모델 × 45개 동결 프롬프트 = 135회 실제 추론; 모델별 미관측 질문 42개. 사용자 보고 평가 45개 중 정답 15, 오답 9, 미판정 21(전체 정확도 33.33%, 분류된 사례만 62.5%). 독립 블라인드 평가가 아니다. V3 fast 1,000개 학습은 검증 데이터 학습 미사용 기록이 있으나 독립 품질 검증 완료를 뜻하지 않는다.

## RAG: 서로 다른 평가군

| 방법 | 기존 24문항 Recall@3 | 신규 20문항 Recall@3 | 신규 MRR@3 | 신규 평균 구성요소 시간(초) |
|---|---:|---:|---:|---:|
| Sparse | 1.0000 | 0.6250 | 0.61458 | 0.00108 |
| Dense | 0.7500 | 0.6875 | 0.60417 | 0.25569 |
| Hybrid | 1.0000 | 0.8125 | 0.72917 | 0.25678 |
| Adaptive | 미측정 | 0.84375 | 0.82292 | 0.05765 |

신규 평가: 16 양성·4 음성, adaptive fallback 8회, 네 방식 모두 무관 질문 거절률 1.0 및 증거 누출 0 기록. 단일 데이터셋 내 관측이며 실제 사용자 전체에 일반화하지 않는다. 기존 24문항과 직접 합산하지 않는다.

## Persona / Memory / 최종 검증

| 단계 | 검사 결과 |
|---|---|
| V3-R3-Memory | 30/30 유효 응답, 메모리 9/9, 격리 2/2, 중복 0 |
| V4 Unified | 66개 중 unified 생성 49, 중복 15, 메모리 3/9 |
| V4-R3 비교 | 66개 중 unified 생성 38, 중복 8, 메모리 9/9, 보호 12/12 |
| V4-R4 Compact Actor | 24개 응답 중 unified 23, 중복 0, 메모리 9/9, 격리 2/2, 보호 12/12 |
| V4-R4-Final-Recovery-V1 | 기능 24/24, 유효 합계 50/50 (기존 identity 시험 1개 superseded), 배포 14/14 |
| 최종 통합 | 장면 실제 VLM, 증거 VLM 5/5, 자동 검사 31/31, 멘토 7회(생성 5·규칙 1·fallback 1) |
| Judge | 자동 검사 23/23, 보고서 HTTP 200, 중복 409, solved=true |

VLM 관찰은 검증된 증거가 아니며 자체로 증거 해금/판정에 영향을 주지 않는 기록이 있다. 최종 통합 및 Judge 기록은 서로 다른 시험이며 합산 정확도로 표현하지 않는다. 사람 의미 검토 및 완전한 재현 미완료.

## 원본 근거

백업 `RESEARCH_EVIDENCE`의 01_QLORA_V1~09_ENVIRONMENT 분류에 있는 `training_result.json`, `final_training_comparison.json`, `full_evaluation_result.json`, `review_summary.json`, `benchmark_result.json`, `evaluation_result.json`, 각 단계 `evaluation_summary.json`, `final_runtime_recovery_manifest.json`, `deployment_result.json`, `integration_summary.json`, `judge_test_summary.json`을 사용했다. 원문 응답, 정답과 민감 경로는 공개 문서에 옮기지 않았다.


## 발표 PPT와 비교한 추가 기록

- V2 합성 데이터 159개/검증 27개, V3 한국어 실제 대화 데이터 기반 학습 1,000개/검증 200개. 원본 대화 ID·정확 일치 텍스트 중복 0건은 의미 중복 제거와 다르다(발표 PPT 7–9). V3 검증 200개 정량 결과 미확보.
- 사람 Persona 검토: Base 5/15, V1 4/15, V2 6/15. 판별 불가 각각 7/8/6. 독립 블라인드 평가 아님.
- V3-R2: 원본 PPT 20–21의 3버전×3용의자×10질문(90응답) 비교. 초기 V3 사용 1/30 → R2 25/30, 반복 답변 12→0. 질문 라우팅과 학습의 결합 결과이며 단독 학습 효과가 아니다. 이는 발표 자료에 기재된 비교로 최종 복구 테스트와 별개다.
- Multi-LoRA 후속 6조합×12응답: V2 only 12/12, V3 only 11/12, 0.7/0.3 11/12, 0.5/0.5 10/12, 0.3/0.7 11/12, 1.0/1.0 12/12 자동 Guard. 모든 조합 사람 Persona 품질 검증 미완료.
- 원본 PPT 24의 Ultimate 39개 응답 비교와 70/70 객관 점수는 기존 버전 사례. V4-R4 결과 및 사람 평가와 합산하지 않는다.
