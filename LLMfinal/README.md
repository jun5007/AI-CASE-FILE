# AI CASE FILE — LLMfinal

**[최종 수정 발표자료 PPTX](presentation/AI_CASE_FILE_Final_Presentation_compact.pptx)** · [발표자료 안내](presentation/README.md) · [최종 연구보고서 PDF](docs/report/AI_CASE_FILE_Final_Report.pdf)

> 기말 채점용 폴더. [제출 점검·전체 소스 및 사건 데이터 복원 안내](submission/README.md) · [전체 원본 소스 ZIP](submission/AI_CASE_FILE_source_and_fictional_case.zip). 2026-12-12 벤치마크 7개 복원 후 전체 소프트웨어 테스트 427/429 통과, 누락 파일 2개로 실패; 전체 재현 미완료. 비공개 채점 검토용.

LLM·VLM·RAG 기반 한국어 대화형 추리 게임 연구 프로젝트

> **비공개 검토용 — 공개 및 실행 재현 승인 전.** 2026-12-09 백업 리비전 `V4-R4-Final-Recovery-V1` 기준. 실제 소스와 보존된 실험 로그에서 확인한 결과를 정리했다. 모델 가중치·토큰화 학습 데이터·V3 가공 데이터·일부 비공개 응답 및 서버 환경 설정은 미포함이다. 12월 12일 자체 제작 사건 JSON 5개와 원본 이미지 5개를 추가했으며, 전체 최신 게임 실행은 아직 검증되지 않았다.

## 교수님 채점 기준별 제출 현황

| 항목 | 현재 상태 |
|---|---|
| 지정 폴더명 `LLMfinal` | 충족 |
| 소스코드 | 확보분 등록, 서버 누락분 확인 필요 |
| 실제 데이터 | 자체 제작 사건, V1/V2 검수 데이터 330개, 평가 질문 200개 및 벤치마크 7개 등록; 토큰화·V3 데이터 미완비 |
| 수정 발표자료 | PPTX 경량 사본 등록; 영상 재생 미검증 |
| 재현성 | 복원 테스트 427/429 통과; 전체 재현 미완료 |
| 직접 개발 증빙 | 개발 이력 및 실험 기록 등록 |
| 기한 내 제출 및 열람 권한 | 공식 제출 확인 및 교수님 접근 권한 확인 필요 |

학교 서버에서 회수할 파일은 [제출 점검 문서](submission/README.md)와 [기대 데이터 경로·해시 목록](datasets/manifests/expected_datasets.json)을 기준으로 확인한다. 제한 데이터는 허가 없이 재배포하지 않는다.

## 최종 연구개발 보고서

[PDF 보고서 (14쪽)](docs/report/AI_CASE_FILE_Final_Report.pdf) · [Word 원본](docs/report/AI_CASE_FILE_Final_Report.docx) · [보고서 작성 및 재현 안내](docs/report/README.md)

2026년 12월 11일 작성. 연구 배경, 데이터 구축, QLoRA 학습, Adaptive RAG 실험, 실패 및 개선, 최종 통합 검증, 실제 화면과 향후 과제를 정리한 비공개 검토용 보고서입니다.

## 연구 재현 및 증빙 자료

- [시작하기](GETTING_STARTED.md) — 기본 API 확인 및 제한 사항
- [개발 환경](docs/DEVELOPMENT_ENVIRONMENT.md) · [데이터 구성 및 이용 범위](docs/DATASET.md)
- [QLoRA 실제 학습 코드 (V1·V2·V3)](training/README.md) — 서버 경로만 일반화한 검토 사본
- [연구 증빙](research/README.md) — 보존된 원본 로그에서 추출한 15개 집계/설정 파일과 7개 선별 런타임 모듈

이전 검증(2026-12-11): 작업 환경에서 기본 API HTTP 200 확인. 관련 테스트 11개 중 8개 통과, 원본 사건 파일이 필요한 3개는 실패했다. 최신 런타임·모델·전체 실행 재현은 미완료다. 당시 원본 학습 데이터 및 가중치는 미포함이었다.

## 데이터·모델 및 재현성

- [V1 최종 검수 144개](datasets/v1_reviewed) · [V2 최종 검수 186개](datasets/v2_reviewed). 2026-12-12 원격 JSONL 5개 SHA-256 및 행 수 5/5 일치, 330개 JSON 파싱 성공. 전체 학습 재현을 의미하지 않는다.

- [Data Card](datasets/DATA_CARD.md) · [데이터 접근 안내](datasets/README.md) · [Model Card](models/MODEL_CARD.md)
- [V1 초기 합성 후보 데이터](datasets/v1_initial_candidate) — 생성기 재실행으로 학습/검증/시험 96/24/24개, 3개 원래 파일 SHA-256 일치 확인. **실제 학습에 사용한 최종 검수본과 구분한다.**
- [원본 전처리 코드 8개](training/preprocessing/README.md) · [학습 패키지 버전 기록](training/requirements.txt)
- [재현 가이드 및 자동 데이터·환경 검증](reproducibility/README.md) · [실제 검증 결과](reproducibility/validation.json)

V1 초기 후보 재생성과 V2 초기 후보 생성기 실행을 검증했고, V1/V2 최종 검수 데이터 330개를 등록했다. 토큰화 데이터, V3 가공 데이터 및 전처리 전체 코드, 어댑터 원본은 미확보 상태다. 전체 GPU 재학습은 수행하지 않았다. AI Hub 원문·가공본은 재배포하지 않는다.

## 실제 게임 화면

다음 이미지는 실제 게임을 다시 생성한 것이 아니라 기존 발표 PPT에 삽입된 화면을 추출한 것이다. 일부는 증거·정답 노출을 피하도록 잘랐다. Ultimate 화면이며 V4-R4의 신규 시연으로 해석하지 않는다. 비공개 검토용이며 자산 공개 권한 미확인.

![게임 시작 화면](docs/images/01_game_intro.png)

| 현장 조사 | 용의자 심문 |
|---|---|
| ![현장 조사](docs/images/02_scene.png) | ![심문](docs/images/03_interrogation.png) |

![AI 수사 파트너](docs/images/04_investigation_partner.png)

## 연구 문제

자유로운 자연어 심문에서 용의자별 말투와 지식 경계를 유지하고, 발견한 증거만 활용하게 하며, 생성 모델의 오류를 통제하는 추리 게임을 구현했다. 초기 규칙 기반 MVP를 시작으로 로컬 LLM, 검색, 페르소나 파인튜닝, 시각 관찰, 보고서 평가를 단계적으로 결합했다.

## 주요 구성

- FastAPI 기반 게임 API와 HTML/CSS/JavaScript UI
- Qwen3-8B 로컬 추론 및 QLoRA V1·V2·V3 학습 실험
- 한국어 문자 n-gram 희소 검색, Qwen3-Embedding-0.6B 밀집 검색, RRF 및 Adaptive RAG
- 역할별 지식 경계, 증거 기반 답변, 세션별 대화 메모리
- Qwen3-VL-2B-Instruct 기반 시각 관찰 및 OCR; 관찰 결과와 검증된 증거는 구분
- 최종 보고서 규칙 검증 및 LLM Judge 보조 분석

## 데이터 및 학습

- [C.R.I.M.E. Corpus](https://research.birmingham.ac.uk/en/datasets/crime-the-corpus-of-recorded-investigative-media-and-evidence-bas/): 영어 법과학 대화 코퍼스의 13개 대화 특징을 분석했다. 화자 역할·학습 이용권한 미확인으로 원문 직접 학습하지 않았다. V2 합성 데이터 159개 중 특징 참고 33개(20.8%), 검증 27개.
- [AI Hub 044. 페르소나 대화(71302)](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=&currMenu=115&dataSetSn=71302&topMenu=100): 발표 기록상 원본 대화 28,768개, 발화 519,072개. V3 학습 1,000개 및 검증 200개로 선정. 검증 정량 결과 미확보. 원본·가공 데이터 공개 권한 미검증.
- 공식 출처, 데이터 접근 방법 및 프로젝트 가공 범위: [데이터 출처 및 이용 안내](docs/DATASET.md#공식-데이터-출처-및-접근-방법). 원문은 별도 권리 확인 없이 재배포하지 않는다.
- 아래는 발표 자료에 포함된 V2-R1 실제 step별 학습 Loss 그래프.

![V2 학습 Loss](docs/images/05_training_loss.png)

## 실험 결과 요약

| 실험 | 보존 기록의 결과 | 해석 제한 |
|---|---|---|
| QLoRA V1 | 96개 학습, 48 steps; assistant NLL 3.171 → 0.659 | 의미 품질 검토 미완료 |
| QLoRA V2 | 159개 학습, 80 steps; 3조건 × 45개 = 135 추론 | 독립 블라인드 검토 미완료 |
| QLoRA V3 fast | 1,000개 학습, 250 steps | 타 버전과 학습 loss 직접 비교 불가 |
| Adaptive RAG | 신규 20문항에서 Recall@3 0.84375, MRR@3 0.82292 | 양성 16·음성 4, 일반화 보장 아님 |
| 최종 복구 | 기능 검사 24/24, 배포 14/14, 통합 자동 검사 31/31 | 의미적 품질 검토 미완료 |
| Judge | 자동 검사 23/23, 보고서 제출 및 중복 차단 확인 | Judge 의미 검토 미완료 |

## 발표 이후 최종 리비전

발표 PPT의 V3-R2 질문별 라우팅과 12/9 V4-R4 최종 복구는 서로 다른 시스템 버전이다. V4는 동일 Base의 V2/V3 어댑터 가중치 0.7/0.3 혼합, Compact Actor 및 메모리·VLM 복구로 개선했다. 선택 조합이 사람 평가에서 최상임을 입증하지 않았다. 최신 검증은 실제 로그 기준이며 사람 의미 검토는 미완료다.

## 구조

`source/` — 기본 게임 코드 및 테스트 원본, `training/` — 실제 학습 코드 검토 사본, `research/` — 집계 로그 및 선별 런타임 코드, `docs/` — 연구 보고서와 문서.

## 문서

- [개발 이력](docs/DEVELOPMENT_HISTORY.md)
- [학습 및 평가](docs/EXPERIMENTS.md)
- [아키텍처](docs/ARCHITECTURE.md)
- [상담·발표 피드백](docs/PRESENTATION.md)
- [재현성 및 공개 점검](docs/RELEASE_REVIEW.md)
- [수치 CSV](docs/metrics.csv)
- [PPT 이미지 출처 및 공개 범위](docs/IMAGE_PROVENANCE.md)

## 실행 관련 안내

이 패키지는 실행 배포본이 아니다. 원본 `source/requirements*.txt`는 그대로 유지했으나 패키지 설치 및 실서비스 실행을 재검증하지 않았다. 최종 런타임과 기존 MVP는 별도 진입점을 사용한다. 추가 누락된 사건 검증 리소스, 모델/어댑터, 런타임 설정, 데이터 사용 권한을 검토한 후 실행 안내를 확정해야 한다.


비공개 학습·실험 원본 및 민감한 파일은 별도 로컬 연구 백업으로 보존한다. 이 저장소는 전체 실행 가능한 배포본이 아니다.

### 2026-12-12 추가 복원 검증

2026-12-12: 11월 26일 백업의 원본 벤치마크 JSON 7개 복원 후 임시 복원 사본에서 전체 pytest 429개 재실행 결과 427 통과 / 2 실패(28.16초). 이전 실패 중 벤치마크 누락 관련 33개는 별도 재실행에서도 모두 통과(13.30초). 남은 실패 원인은 원본 파일 2개 누락이며 전체 최신 LLM 게임 실행 및 GPU 재학습 성공을 의미하지 않는다.

[원본 벤치마크](source/benchmarks) · [평가 질문 200개](research/evaluation_inputs) · [복원 해시 및 결과](reproducibility/recovered_benchmarks_manifest.json) · [연구 평가 백업 인벤토리](research/evaluation_backup_inventory.json)
