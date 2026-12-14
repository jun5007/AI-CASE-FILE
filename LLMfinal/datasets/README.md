# 데이터 다운로드 및 재현 안내

## Current submission status (2026-12-13)

- V1/V2 reviewed datasets: included, 330 records.
- V1/V2 tokenized datasets: included.
- V3 raw, processed and tokenized data: preserved locally.
- V3 independent Windows reproduction: 6/6 SHA256 matches.
- V3 tokenized files and historical maps: excluded from current tree; preserve authorized originals locally. New map-free preprocessing is available in ../reproducibility/prepare_v3_from_aihub.py.
- See [current submission guide](../README.md).

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


## 1. 제출 데이터와 외부 데이터

| 데이터 | 확보 방법 | 연구 사용 범위 |
|---|---|---|
| 자체 제작 사건 JSON 및 이미지 | [사건 JSON](../source/cases), [이미지](../source/static/assets), [전체 소스 ZIP](../submission/AI_CASE_FILE_source_and_fictional_case.zip) | 게임 실행 |
| V1 자체 합성 초기 후보 | [v1_initial_candidate](v1_initial_candidate) | 학습 96 / 검증 24 / 시험 24 후보; 최종 검수본과 다름 |
| V1 최종 검수 데이터 | [v1_reviewed](v1_reviewed) | 학습 96 / 검증 24 / 시험 24 |
| V2 최종 검수 데이터 | [v2_reviewed](v2_reviewed) | 학습 159 / 검증 27 |
| C.R.I.M.E. Corpus | [공식 DOI](https://doi.org/10.7910/DVN/MLMB6E) · [대학 데이터 레코드](https://research.birmingham.ac.uk/en/datasets/crime-the-corpus-of-recorded-investigative-media-and-evidence-bas/) | V2 대화 특징 분석; 원문 직접 학습 아님 |
| AI Hub 044 페르소나 대화 | [공식 다운로드 페이지](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302) | V3 fast 학습 1,000 / 검증 200 |

외부 원본은 이용 조건에 따라 평가자가 직접 확보한다. [AI Hub FAQ](https://aihub.or.kr/aihubnews/faq/list.do) 및 [이용 정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do) 참조. 링크 제출에 대한 담당 교수의 승인 여부는 미확인이다.

## 2. 원본 파일 배치 (권장 로컬 준비 경로)

```text
LLMfinal/
  datasets/
    raw/
      crime_corpus/
        forensic_transcript_df.csv
      korean_persona/
        (AI Hub Training / Validation 원천 및 라벨링 파일)
```

위 경로는 원본 정리용 권장 위치이며 기존 전처리 코드가 자동으로 읽는 경로로 검증된 것은 아니다. 다운로드한 파일은 로컬에만 보관한다. 실제 학습 입력 위치는 [기대 데이터 경로 및 해시](manifests/expected_datasets.json)에 기록된 private/ 하위 경로를 따른다. 형사법 데이터는 실제 학습 사용 증빙이 확인되지 않아 필수 입력으로 지정하지 않는다.

## 3. 실행 순서와 현재 검증 범위

1. 저장소를 복제하고 LLMfinal 디렉터리로 이동한다.
2. 자체 제작 데이터는 동봉 파일을 사용하고 외부 원본은 위 공식 경로에서 직접 다운로드한다.
3. [전처리 안내](../training/preprocessing/README.md)의 실제 스크립트와 입력 조건을 확인한다. V1 초기 후보 재생성은 검증되었으나 V1·V2 최종 검수 파일은 등록 완료했고, 토큰화 파일·V2 중간 자료·V3 전체 전처리 구현은 학교 서버에서 추가 확보해야 한다.
4. `python reproducibility/verify_dataset.py v1_initial_candidate` 명령으로 동봉 후보의 해시와 레코드 수를 검증한다. 등록된 최종 검수본은 `python reproducibility/verify_dataset.py v1_reviewed --directory datasets/v1_reviewed` 및 `python reproducibility/verify_dataset.py v2_reviewed --directory datasets/v2_reviewed`로 확인한다. 토큰화 입력을 확보한 후 v1_tokenized, v2_tokenized, v3_tokenized 그룹도 검증한다.
5. [학습 코드 안내](../training/README.md), [모델 준비](../models/README.md), [재현 절차](../reproducibility/README.md)를 따라 모델과 환경을 준비한다.
6. [게임 실행 안내](../GETTING_STARTED.md) 및 [소스 복원 절차](../submission/README.md)를 따른다. 기본 API와 전체 최신 LLM 실행은 서로 다른 검증 단계다.

학교 서버의 과거 학습·실행 기록은 보존되어 있으나, 현재 제출물만으로 원본 다운로드부터 최종 학습 및 최신 게임 실행까지 재현된 것은 아니다. 누락 파일을 확보하고 별도 환경에서 전체 실행을 확인해야 한다.

[Data Card](DATA_CARD.md) · [데이터 공식 출처 및 연구 범위](../docs/DATASET.md) · [재현 절차](../reproducibility/README.md)

2026-12-12 원격 커밋 `c4d4dbe7a697c7496dd8e175319165aa2069694f`의 최종 검수 JSONL 5개를 다시 읽어 SHA-256 및 행 수를 기존 매니페스트와 비교했다. 5/5 일치, 330/330 JSON 레코드 파싱 성공. 개인정보 및 외부 원문 포함 여부의 독립 검토와 전체 학습 재현은 별도 확인 대상이다.
