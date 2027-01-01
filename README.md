**한국어 / Original** · [English overview](README_EN.md)

# AI CASE FILE

[Portfolio / 포트폴리오](https://jun5007.github.io/ko/) · [GitHub profile](https://github.com/jun5007)

**Quick links / 빠른 탐색:** [제출 자료](#기말-제출-자료) · [시스템](#시스템-구성) · [실험](#실험으로-확인한-것) · [실행](#실행-및-재현-방법)

**증거를 찾고, 용의자에게 직접 질문하며, 진술의 모순을 추리하는 한국어 AI 게임**

LLM · VLM · RAG 기반 대화형 추리 시스템  
순천향대학교 AI빅데이터학과 | LLM 기말 프로젝트 | 이석준

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![LLM](https://img.shields.io/badge/LLM-Qwen3--8B-5146A5) ![QLoRA](https://img.shields.io/badge/Training-QLoRA-5146A5) ![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)

최종 시스템: `V4-R4-Final-Recovery-V1`.

## 기말 제출 자료

**[LLMfinal — 교수님 검토용 전체 제출 폴더](LLMfinal/)**

[최종 결과보고서 Word](LLMfinal/docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx) · [최종 발표자료 · 48장](LLMfinal/presentation/AI_CASE_FILE_최종.pptx) · [실행 방법](LLMfinal/GETTING_STARTED.md) · [학습 재현](LLMfinal/training/TRAINING_REPRODUCTION.md)

작성자는 모델 응답과 실험 결과를 검토하고 문제점을 찾아 개선 방향을 결정했으며, 최종 PPT·보고서·프로젝트 문서의 구성과 편집을 담당했다. ChatGPT는 조사·분석·문서 초안을, Codex는 코드 구현·테스트·저장소 관리를 보조했다. [상세 기여 범위](LLMfinal/docs/AI_USAGE_AND_CONTRIBUTIONS.md).

## 프로젝트 개요

정해진 선택지가 아닌 자연어 질문을 받아 용의자가 답하는 추리 게임이다. 자유로운 대화는 Qwen3-8B가 담당하고, 사건의 사실·증거 공개·최종 판정은 Python으로 통제한다. VLM 관찰은 확정 증거와 구분한다.

추리 예능 〈크라임씬〉의 자유 심문 방식에서 아이디어를 얻었다. 핵심 연구 질문은 **LLM의 자유 대화를 허용하면서 사건의 사실과 용의자의 지식 경계를 어떻게 유지할 것인가?** 이다.

| 게임 기능 | 적용 기술 |
|---|---|
| 용의자 심문 | Qwen3-8B, QLoRA, V2/V3 혼합 추론 |
| 증거 검색 | Sparse Retrieval, Adaptive Dense RAG, Qwen3-Embedding-0.6B |
| 이미지 관찰 | Qwen3-VL-2B-Instruct, 미검증 관찰 정보 분리 |
| 수사 도우미 | 대화·조사 메모리, 응답 검증 |
| 보고서 판정 | Python 객관 채점, LLM Judge 별도 의견 |
| 웹 서비스 | FastAPI 및 웹 UI |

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

[최종 결과보고서 Word](LLMfinal/docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx) · [원본 로그](LLMfinal/research/verified_originals/)

### 파인튜닝 비교

동일한 별도 시험 24개에서 관측한 결과다.

| 지표 | Base | V1 |
|---|---:|---:|
| Assistant NLL | 3.171 | 0.659 |
| Perplexity | 23.831 | 1.932 |
| ROUGE-L F1 | 0.104 | 0.264 |

참조 답변 예측이 개선되었지만 추리 정확도나 인물 구분 개선의 증명은 아니다.

### 검색 방식 비교

동일 질문 20개(관련 16개, 무관 4개)의 기존 실험 기록이다.

| 방식 | Recall@3 | MRR@3 | 평균 검색 구성요소 시간 |
|---|---:|---:|---:|
| Sparse | 62.50% | 61.46% | 1.08 ms |
| Dense | 68.75% | 60.42% | 255.69 ms |
| Hybrid | 81.25% | 72.92% | 256.78 ms |
| Adaptive | **84.375%** | **82.29%** | 57.65 ms |

Adaptive는 Sparse보다 Recall@3가 21.875%p 높았고 Hybrid보다 평균 검색 구성요소 시간이 약 77.5% 짧았다. 작은 표본에서 관측한 결과이며 일반적인 우월성이나 전체 응답 속도를 입증하지 않는다.

질문별 차이도 보존된 16개 관련 질문에서 탐색적으로 비교했다: Adaptive−Sparse는 평균 +21.875%p(개선 4·동일 12·악화 0, 양측 sign-flip p=0.125), Adaptive−Dense는 +15.625%p(4·11·1, p=0.250), Adaptive−Hybrid는 +3.125%p(1·14·1, p=1.000)였다. 표본이 작고 독립 시험군이 아니므로 통계적 우월성을 입증한 결과로 해석하지 않는다. [질문별 분석](LLMfinal/docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx).

[원본 검색 결과](LLMfinal/research/verified_originals/rag/evaluation_result.json) · [기존 실험 재계산 코드](LLMfinal/reproducibility/evaluate_archived.py)

## 모델 학습 및 데이터

Qwen3-8B 기반, RTX 4070 12GB 환경에서 NF4 4-bit QLoRA로 세 어댑터를 독립 학습했다.

| 구분 | V1 | V2 R1 | V3 Fast |
|---|---:|---:|---:|
| 학습 / 검증 | 96 / 24 | 159 / 27 | 1,000 / 200 |
| 별도 시험 | 24 | — | — |
| Optimizer steps | 48 | 80 | 250 |
| 평균 training loss | 1.14154 | 1.31383 | 2.03634 |

공통 설정: rank 8, alpha 16, dropout 0.05, learning rate 1e-4, seed 42. 데이터와 시퀀스 길이가 다르므로 training loss를 모델 성능 순위로 해석하지 않는다.

V1/V2 데이터와 V1~V3 어댑터를 포함한다. V3 AI Hub 원본·가공 데이터·토큰화 파일·복원 매핑은 공개하지 않는다. 정확한 역사적 학습 재현에는 승인된 원본과 기존 매핑이 필요하다. V1/V2 문장 전수 출처 및 모델 출력의 원문 누출 가능성은 미검증이다.

## 개발 과정과 설계 판단

| 발견한 문제 | 적용한 대응 |
|---|---|
| 일상 질문에도 사건 진술 반복 | 한국어 데이터 및 질문 처리 경로 보완 |
| 이전 진술을 기억하지 못함 | 조사 메모리와 세션 격리 |
| 용의자별 성격 구분 부족 | 페르소나 학습 및 응답 제어 |
| 이미지 해석을 사실로 오인할 위험 | VLM 관찰과 확정 사건 사실 분리 |
| Judge가 점수를 변경할 위험 | 결정론적 객관 채점과 생성 의견 분리 |

Base/V1/V2 인물 판별 결과는 5/15, 4/15, 6/15로, 학습만으로 충분한 인물 구분을 확보하지 못했다. V2/V3 혼합 비율의 최적성과 VLM의 게임 기여도도 입증되지 않았다.

[개발 이력](LLMfinal/docs/DEVELOPMENT_HISTORY.md) · [실험 상세](LLMfinal/docs/EXPERIMENTS.md)

## 검토 목적별 빠른 안내

| 확인할 내용 | 자료 |
|---|---|
| 실제 실행 구조와 신뢰 경계 | [아키텍처](LLMfinal/docs/ARCHITECTURE.md) · [기술 검토 가이드](LLMfinal/docs/REVIEWER_GUIDE.md) |
| 프로젝트 목적과 결과 | [최종 결과보고서 Word](LLMfinal/docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx) |
| 실제 학습·실험 근거 | [원본 기록](LLMfinal/research/verified_originals/) |
| 데이터와 공개 범위 | [Data Card](LLMfinal/datasets/DATA_CARD.md) |
| 모델 어댑터 및 해시 | [모델 매니페스트](LLMfinal/models/trained_model_manifest.json) |
| 실행과 CPU 체험 | [시작 가이드](LLMfinal/GETTING_STARTED.md) |
| GPU 학습 | [학습 재현 가이드](LLMfinal/training/TRAINING_REPRODUCTION.md) |

## 실행 및 재현 방법

### GPU 없이 파일 확인

Git과 Python 3.9 이상을 준비한 뒤 실행한다.

```bash
git clone https://github.com/jun5007/AI-CASE-FILE.git
cd AI-CASE-FILE
python LLMfinal/reproducibility/check_submission.py --metadata-only
```

### CPU 체험 및 실제 GPU 실행

- GPU 없는 체험: [CPU 규칙 기반 데모 및 독립 설치 검사](LLMfinal/GETTING_STARTED.md). 기반 모델 설치 없이 실행할 수 있지만 실제 LLM/VLM 추론은 하지 않는다.
- 실제 AI 게임 실행: Qwen3-8B, Qwen3-Embedding-0.6B, Qwen3-VL-2B-Instruct 기반 모델을 별도로 준비한다. 학습 어댑터는 Git LFS로 제공되며, 기존 어댑터를 사용할 때 재학습은 필요하지 않다.
- GPU 재학습: 전체 기반 모델, 승인된 학습 데이터 및 GPU 환경이 필요하다. [학습 재현 가이드](LLMfinal/training/TRAINING_REPRODUCTION.md) 참조.

파일 검사는 새 모델 추론이 아니다. 독립 Linux GPU 설치 및 전체 재실행은 미검증이다. 외부 기반 모델과 원본 데이터는 공식 다운로드 경로를 안내한다. AI Hub 원본 및 유래 토큰화 데이터·매핑은 제출 트리와 공개 Git 이력에서 제외했다. AI Hub 데이터는 신청 자격과 이용 승인이 필요하므로 교수님이 비로그인 상태에서 V3 전체 학습 데이터를 즉시 받을 수 없다. 이력 정리의 원격 반영 상태와 남은 공개 위험은 [공개 감사 기록](LLMfinal/docs/PUBLIC_RELEASE_AUDIT_20261215.md)을 참고한다.

## 제출 폴더 구조

| 경로 | 내용 |
|---|---|
| [source/](LLMfinal/source/) | 게임 엔진, API, 웹 UI, 테스트 |
| [private/](LLMfinal/private/) | 런타임 및 보존된 개발 이력 ([파일 구성표](LLMfinal/private/RUNTIME_FILE_MAP.md)) |
| [datasets/](LLMfinal/datasets/) | 데이터 및 출처 |
| [models/](LLMfinal/models/) | 모델 어댑터 및 해시 |
| [training/](LLMfinal/training/) | 학습 코드 및 재현 안내 |
| [reproducibility/](LLMfinal/reproducibility/) | 검사·실행 준비·실험 재계산 |
| [research/](LLMfinal/research/) | 연구 기록 및 원본 증빙 |
| [docs/](LLMfinal/docs/) | 보고서 및 설계 문서 |
| [presentation/](LLMfinal/presentation/) | 최종 발표자료 |

## 작성자 기여 및 AI 도구 활용

작성자는 프로젝트 기획과 주요 의사결정, 모델·시스템 평가 결과 검토 및 개선 방향 결정, 최종 PPT·보고서·프로젝트 문서의 구성·작성·편집을 담당했다. ChatGPT는 기술 조사·전략 검토·평가 결과 해석·문서 초안 및 문장 수정을, Codex는 코드 구현·디버깅·전처리·학습 및 평가 스크립트·테스트·GitHub 관리를 보조했다. [기여 범위와 AI 활용 상세](LLMfinal/docs/AI_USAGE_AND_CONTRIBUTIONS.md).

## 권리와 이용 조건

프로젝트 전체에 적용되는 오픈소스 라이선스는 지정하지 않았다. 코드를 다시 쓰려면 먼저 문의가 필요하다.

- 기반 모델 Qwen3-8B와 Qwen3-VL-2B-Instruct: Apache-2.0 ([출처 기록](LLMfinal/models/base_model_license_sources.json)). 가중치는 포함하지 않는다.
- AI Hub 데이터: 재배포하지 않으며 이용 승인을 받아 직접 확보해야 한다.
- 데이터별 출처와 공개 범위: [Data Card](LLMfinal/datasets/DATA_CARD.md)

---

기존 루트 자료와 이전 개발 기록은 보존한다. 채점 기준 경로는 **LLMfinal/**이다.

[실행 경로 및 보존 구조 / Repository layout](REPOSITORY_LAYOUT.md)
