# AI CASE FILE

**증거를 찾고, 직접 질문하며, 진술의 모순을 추리하는 한국어 LLM 게임**

순천향대학교 AI빅데이터학과 LLM 기말 프로젝트. 최종 시스템: V4-R4-Final-Recovery-V1.

## 기말 제출 자료

**[LLMfinal — 교수님 검토용 전체 제출 폴더](LLMfinal/)**

[최신 결과보고서 (2026.12.14)](LLMfinal/docs/report/README.md) · [Markdown 본문](LLMfinal/docs/report/FINAL_REPORT_20261214.md) · [최종 PPT 49장](LLMfinal/presentation/AI_CASE_FILE_Final_Presentation.pptx) · [실행 방법](LLMfinal/GETTING_STARTED.md) · [학습 재현](LLMfinal/training/TRAINING_REPRODUCTION.md)

## 무엇을 만들었는가

정해진 선택지가 아닌 자연어 질문을 받아 용의자가 답하는 추리 게임이다. 자유로운 대화는 Qwen3-8B가 담당하고, 사건의 사실·증거 공개·최종 판정은 Python으로 통제한다. VLM 관찰은 확정 증거와 구분한다.

공개본의 기존 시연 이미지·영상은 권리 미확인으로 대체되었다. 실제 실행 여부는 아래 실험 기록과 원본 로그로 확인할 수 있으며, 대체 화면을 실제 시연 증거로 해석하지 않는다.

## 시스템 구성

```mermaid
flowchart TD
    A[플레이어 질문과 증거 조사] --> B[FastAPI 세션]
    B --> C[사건 상태 및 증거 공개 규칙]
    B --> D[대화 메모리와 근거 검색]
    D --> E[Qwen3-8B 및 V2/V3 어댑터]
    E --> F[응답 검증]
    B --> G[VLM 관찰: 미검증 정보]
    B --> H[Python 최종 판정 및 LLM Judge 의견]
```

[상세 시스템 구조](LLMfinal/docs/ARCHITECTURE.md) · [전체 구현과 개발 기록](LLMfinal/README.md)

## 실험으로 확인한 것

| 질문 | 실제 결과 | 해석 |
|---|---|---|
| 파인튜닝 효과 | V1 별도 시험 24개: NLL 3.171 → 0.659 | 참조 답변 예측 개선, 추리 능력의 증명은 아님 |
| 근거 검색 방식 | 신규 질문 Recall@3: Sparse 62.5% → Adaptive 84.375% | 관련 질문 16개 기준, 한 사건의 검색 성능 |
| 인물 성격 표현 | Base/V1/V2 사람 판별 5/15, 4/15, 6/15 | 추가 학습만으로는 부족했음 |
| 서비스 검증 | 학교 서버 pytest 434개 통과, VLM 증거 이미지 5/5 실행 | 소프트웨어 검사와 모델 의미 품질은 별개 |
| 독립 Windows CPU 재현 | 새 환경 433 통과 / 1 제외 / 0 실패; 브라우저 현장·증거·심문·탐정 대화 확인 | 규칙 기반 기능 검증, POSIX 전용 권한 검사 제외 |

[실험 기록 및 한계](LLMfinal/docs/report/FINAL_REPORT_20261214.md) · [원본 로그](LLMfinal/research/verified_originals/)

## 검토 목적별 빠른 안내

| 확인할 내용 | 자료 |
|---|---|
| 프로젝트 목적과 결과 | [최신 결과보고서](LLMfinal/docs/report/FINAL_REPORT_20261214.md) |
| 실제 학습·실험 근거 | [원본 기록](LLMfinal/research/verified_originals/) |
| 데이터와 공개 범위 | [Data Card](LLMfinal/datasets/DATA_CARD.md) |
| 모델 어댑터 및 해시 | [모델 매니페스트](LLMfinal/models/trained_model_manifest.json) |
| 실행과 CPU 체험 | [시작 가이드](LLMfinal/GETTING_STARTED.md) |
| GPU 학습 | [학습 재현 가이드](LLMfinal/training/TRAINING_REPRODUCTION.md) |

## 어떻게 확인하는가

- GPU 없이 파일·기록 확인: `python LLMfinal/reproducibility/check_submission.py --metadata-only` (Git 복제 및 Python 3.9 이상 필요; V3 유래 데이터 검사는 허가된 환경에서만 별도 옵션 사용).
- GPU 없는 체험: [CPU 규칙 기반 데모 및 독립 설치 검사](LLMfinal/GETTING_STARTED.md). 실제 LLM/VLM 추론은 하지 않는다.
- 게임 실행: [시작 가이드](LLMfinal/GETTING_STARTED.md) 참조. 이미 학습한 어댑터를 사용하며 재학습은 필요하지 않다.
- GPU 재학습: [학습 재현 가이드](LLMfinal/training/TRAINING_REPRODUCTION.md) 참조.

파일 검사는 새 모델 추론이 아니다. 독립 Linux GPU 설치 및 전체 재실행은 미검증이다. 외부 기반 모델과 원본 데이터는 공식 다운로드 경로를 안내한다. AI Hub 원본 및 유래 토큰화 데이터·매핑은 제출 트리와 공개 Git 이력에서 제외했다. AI Hub 데이터는 신청 자격과 이용 승인이 필요하므로 교수님이 비로그인 상태에서 V3 전체 학습 데이터를 즉시 받을 수 없다. 이력 정리의 원격 반영 상태와 남은 공개 위험은 [공개 감사 기록](LLMfinal/docs/PUBLIC_RELEASE_AUDIT_20261215.md)을 참고한다.

기존 루트 자료와 이전 개발 기록은 보존한다. 채점 기준 경로는 **LLMfinal/**이다.
