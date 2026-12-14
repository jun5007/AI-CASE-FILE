# Data Card — Korean Persona SFT

## Current submission status (2026-12-13)

V1/V2 final reviewed and tokenized datasets are included.
V3 reconstruction scripts are included.
Exact V3 data reproduction was verified locally using
the historical mapping files, which remain withheld
pending sharing permission.

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


## 연구 목적 및 구성
가상의 심문 상황에서 인물별 말투, 근거와 관찰 구분, 미확인 사실의 단정 방지, 대화 일관성을 학습하는 한국어 데이터다. 실제 범죄 피해자·용의자의 개인정보를 포함하는 수사 데이터셋으로 사용하지 않는다.

| 단계 | 학습 | 개발 검증 | 시험 | 자료 성격 |
|---|---:|---:|---:|---|
| V1 초기 후보 | 96 | 24 | 24 | 자체 합성; 시나리오별 분리, 실제 사건 정답 미사용 |
| V1 최종 검수 | 96 | 24 | 24 | 초기 후보 수정본, 최종 검수 파일 등록 |
| V2 R1 | 159 | 27 | 45 | 합성; 학습 중 33개에 C.R.I.M.E. 특징 참고, 영어 원문 직접 학습 아님 |
| V3 fast | 1,000 | 200 | 별도 최종 정량 시험 미확보 | AI Hub 페르소나 대화 044(71302) 가공 |

V1 초기 후보의 원본 생성기 재실행 결과를 `v1_initial_candidate/`에 보존한다. 최종 검수에서 바뀐 답변이 있으므로 초기 후보를 그대로 실제 학습에 사용했다고 주장하지 않는다. V2 후보 생성 코드 일부를 보존하지만 최종 검수 train/dev는 등록했으며 중간 분할 원문 및 평가 원문은 추가 확보 대상이다. V3의 가공 및 토큰화 전체 코드는 현재 백업에서 확인되지 않았다.

## 출처와 권리
- [AI Hub 페르소나 대화](https://aihub.or.kr/aihubdata/data/view.do?dataSetSn=71302) / [FAQ](https://aihub.or.kr/aihubnews/faq/list.do) / [이용정책](https://aihub.or.kr/intrcn/guid/usagepolicy.do). 이 연구는 과학기술정보통신부 재원과 한국지능정보사회진흥원 지원으로 구축된 AI Hub 페르소나 대화 데이터를 활용하였다. 신청 및 재배포 조건 준수 필요.
- [C.R.I.M.E. 연구기관 레코드](https://research.birmingham.ac.uk/en/datasets/crime-the-corpus-of-recorded-investigative-media-and-evidence-bas/) — 특징 참고 자료, 직접 학습 원문 아님.
- 자체 합성 V1 후보는 원본 스크립트의 `synthetic_fictional` 표기 및 실제 사건 정답 미사용 선언을 확인했다. 선택한 파일에 대한 민감 패턴 검사 통과; 개인정보 및 외부 권리의 포괄적 법적 검증을 의미하지 않는다. 공개 승인은 별도 필요.
- 2026-12-15 공개 후보 점검: V1 `build_dataset.py`와 V2 `dataset/*.py`의 확인한 생성 경로는 저장소에 적힌 한국어 시나리오·페르소나·답변 템플릿을 로컬에서 조합하며 외부 모델 API 호출은 없다. V2의 C.R.I.M.E.는 특징 참고로 기록되어 있고 원문 직접 학습은 확인되지 않았다. 최종 검수본의 모든 문장이 생성 코드에서 그대로 나왔는지는 입증하지 못했다. 작성자는 ChatGPT·Codex의 공동 개발 보조를 밝혔다. [OpenAI 이용약관](https://openai.com/policies/terms-of-use/)은 이용자에게 출력물 권리를 부여하는 동시에 입력 및 제3자 권리 준수 책임을 둔다. 이 코드·자료를 외부 원문의 재배포 허락으로 해석하지 않는다.

## 품질·누출 검토
V1 초기 후보의 시나리오/질문 정확 일치 기준 분리 검사가 통과했다. V3 R1 토큰화는 원본 기록상 그룹 중복 0, 학습·검증 1,000/200 수용, assistant-only loss 적용. 최초 시도에서 마스킹 실패(학습 873, 검증 175)가 발생해 R1에서 수정했다. BASIC_REGEX_ONLY는 익명화 보증이 아니며 의미 중복·독립적 사람 평가 및 전체 학습 재실행은 미완료다.

[기대 데이터 해시](manifests/expected_datasets.json) · [V3 토큰화 기록](manifests/v3_tokenization_summary.json)

2026-12-12 [V1 최종 검수본](v1_reviewed) 및 [V2 최종 검수본](v2_reviewed) 등록. 원격 JSONL 5개 SHA-256 및 행 수 일치, 330개 파싱 성공. 외부 원본·V3 가공본은 등록하지 않는다. 독립 공유 적합성 검토는 별도 필요하다.
