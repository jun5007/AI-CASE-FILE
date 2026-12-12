# 데이터 구성과 이용 범위

| 데이터 | 목적 | 공개/등록 범위 |
|---|---|---|
| 초기 한국어 합성 Persona | V1 학습 96개 | 초기 후보 및 최종 검수본 등록 |
| C.R.I.M.E. Corpus 특징 참고 합성 | V2 학습 159개 중 33개 특징 참고, 검증 27개 | 합성 최종 검수본 등록; 영어 원문 직접 학습 아님 |
| AI Hub 044 페르소나 대화 (71302) | V3 fast 학습 1,000/검증 200개 | [가공 manifest의 집계·파일 해시](../research/evidence/v3_data_manifest.json) |
| 사건 파일 및 실제 응답 | 추리 게임·평가 | 자체 제작 사건 JSON 5개 등록; 실제 응답은 별도 보존 |

원문·가공 텍스트 재배포 권리, 개인정보 검사, 의미 중복 및 독립 품질 검토가 완료되지 않았다. 데이터 manifest의 BASIC_REGEX_ONLY는 개인정보 제거를 보증하지 않는다. 외부 원문 및 제한 가공본은 재배포 허가 없이 올리지 않는다. 자체 제작 자료는 비공개 채점용으로 등록한다.

## 공식 데이터 출처 및 접근 방법

확인일: 2026-12-11. 원문을 재배포하지 않고 제공기관의 공식 페이지를 연결한다.

| 자료 | 공식 출처 | 본 연구 사용 범위 |
|---|---|---|
| AI Hub 페르소나 대화 (044, 데이터셋 ID 71302) | [데이터 소개·신청·활용 가이드](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=&currMenu=115&dataSetSn=71302&topMenu=100) | V3 fast QLoRA 학습 1,000개 / 개발 검증 200개 |
| C.R.I.M.E. (Coats & Roemling, 2025) | [University of Birmingham 데이터 레코드](https://research.birmingham.ac.uk/en/datasets/crime-the-corpus-of-recorded-investigative-media-and-evidence-bas/) · [Harvard Dataverse DOI](https://doi.org/10.7910/DVN/MLMB6E) | 영어 대화 13개 특징 분석, V2 합성 데이터 159개 중 33개에 특징 참고; 원문 직접 학습 아님 |
| 자체 합성 Persona | 프로젝트 내부 생성, 외부 원문 다운로드 링크 없음 | V1 및 V2 학습용 합성 자료; 최종 검수본 등록 |

### AI Hub 접근 및 재현

공식 페이지에서 데이터 이용 조건과 신청 자격을 확인하고 제공기관 절차에 따라 직접 확보한다. 공식 페이지는 전체 구축량을 대화 세션 31,966개, 발화 576,113개로 안내한다. 이는 프로젝트 발표 기록의 확보 범위나 실제 학습 수와 다르다. [프로젝트 가공 manifest](../research/evidence/v3_data_manifest.json)에는 전처리 후 학습 대화 25,451개, 개발 검증 대화 3,195개, fast 학습/검증 시퀀스 1,000/200개와 시드 42 및 파일 해시가 기록되어 있다. 공식 전체 규모, 확보 범위, 전처리 결과 및 학습 투입량을 동일한 수치로 해석하지 않는다. manifest의 training_status는 데이터 준비 당시 상태이며 학습 완료 기록은 [V3 학습 로그](../research/evidence/training_v3.json)에서 확인한다.

### C.R.I.M.E. 참고 자료

Coats, S. & Roemling, D. (2025). CRIME: The Corpus of Recorded Investigative, Media, and Evidence-based proceedings. Harvard Dataverse. DOI: 10.7910/DVN/MLMB6E. 대학 공식 레코드에서 DOI를 확인했다. DOI 대상 파일 다운로드는 이번에 검증하지 않았다. 연구에서 직접 학습하지 않은 자료이며, 이용권한이나 재배포 허가를 의미하지 않는다.

공식 출처 링크는 원본 확보 경로를 안내할 뿐이다. 실제 가공 데이터의 재배포 권리, 개인정보 검사 및 완전한 학습 재현은 별도 검증이 필요하다. 외부 원문과 모델 가중치는 추가하지 않았다. 자체 제작 사건 JSON은 12월 12일 추가했다.

## 2026-12-11 재현 보완

[Data Card](../datasets/DATA_CARD.md)와 [초기 V1 합성 후보 144개](../datasets/v1_initial_candidate)를 추가했다. 생성기 재실행 결과 당시 후보 해시와 3/3 일치했으나 당시 최종 검수 학습 데이터는 미확보였다. V2 초기 후보 생성기 일부를 실행 검증했으며 전체 V2/V3 재현은 미완료다. [검증 도구와 기대 해시](../reproducibility/README.md). AI Hub 원문 및 가공본의 외부 공유 제한은 [공식 FAQ](https://aihub.or.kr/aihubnews/faq/list.do) 참고.

## 2026-12-12 최종 검수본 등록

[V1 144개](../datasets/v1_reviewed) 및 [V2 186개](../datasets/v2_reviewed) 등록. 원격 JSONL 5개 SHA-256 및 행 수 5/5 일치 확인. 외부 원문은 미등록이며 전체 토큰화 및 학습 재현은 미완료다.
