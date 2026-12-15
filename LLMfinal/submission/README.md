# LLMfinal 제출 자료 및 과거 복구 기록

## 현재 제출 상태 (2026-12-16)

최신 제출본의 기준은 이 폴더가 아니라 상위 [LLMfinal README](../README.md)와 [시작 가이드](../GETTING_STARTED.md)다.

- 최종 결과보고서: [Word](../docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx) 한 개
- 최종 발표자료: [48장 PPTX](../presentation/AI_CASE_FILE_최종.pptx) 한 개
- 재현성 검사: [제출 검사기](../reproducibility/check_submission.py) 및 [Markdown 링크 검사기](../reproducibility/check_markdown_links.py)
- V3 AI Hub 원본·가공 데이터·토큰화 파일·복원 매핑은 이용 승인과 재배포 조건 때문에 공개하지 않는다.
- 아래 내용은 2026-12-12 전후 복구 과정의 역사적 기록이다. 당시의 파일 누락, 45장 발표본, 비공개 제출 상태 및 재현 결과를 현재 상태로 해석하지 않는다.

---

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---

---


교수님 지정 폴더는 대소문자까지 정확히 LLMfinal이다. 이 저장소는 비공개 채점 검토용이며, 공개 배포 승인을 의미하지 않는다. 다른 사람에게 무단으로 공유하지 않는다.

## 코드 및 데이터

- [전체 소스 스냅샷과 자체 제작 가상 사건 데이터](AI_CASE_FILE_source_and_fictional_case.zip): 원본 Python 231개를 포함한 264개 파일, Python AST 검사 231/231 성공. [개별 SHA-256](source_manifest.json). 감사 경로 메타데이터 및 PNG 5개는 ZIP에서 제외했으며 PNG는 별도 원본 파일로 등록했다. 원본 서버 절대경로를 포함한 일부 스크립트는 학교 서버 구조를 전제로 하므로 별도 환경 설정이 필요하다.
- [직접 열람용 코드](../source), [원본 사건 JSON](../source/cases), [원본 이미지 5개](../source/static/assets), [학습 코드](../training), [데이터 카드](../datasets/DATA_CARD.md), [연구 증빙](../research), [최종보고서](../docs/report).
- 압축을 새로운 빈 작업 폴더에서 풀어 원본 구조를 복원한다. `source/cases/private`가 프로젝트 루트의 `private/`를 참조하도록 연결하거나 해당 사건 JSON 3개를 복사한다. PNG 5개는 저장소의 `source/static/assets/`에서 그대로 복사한다. 기존 서버 파일에 덮어쓰지 않는다.
- 2026-12-12 벤치마크 복원 이전 실제 사본에서 `cd source && python -m pytest -q tests --disable-warnings --tb=short` 실행: 429개 중 394 통과 / 35 실패(누락된 평가 fixture 및 보존 결과 파일). 이는 전체 최신 LLM 실행 또는 GPU 재학습 성공을 의미하지 않는다.

## 학교 서버에서 확보해야 할 자료

- V1·V2 토큰화 파일, V3 최종 전처리 전체 코드 및 토큰화 파일, 데이터별 해시.
- 원래 사용한 모델/토크나이저 리비전 및 LoRA 어댑터 가중치, 서버 전용 증거 이미지와 추가 런타임 리소스.
- 누락 테스트 입력(현재 확인된 2개): `source/cases/private/ai-lab-secret.logical-validation.json`, `source/artifacts/stage013b_gemini_results.json`. 서버의 실제 파일로 확보하며 임의 대체하지 않는다.
- [AI Hub 공식 출처 및 이용 제한](../docs/DATASET.md): 원문·가공본은 재배포 허가 없이 GitHub에 넣지 않는다. 교수님과 허용된 데이터 열람/재현 방식을 확인해야 한다.
- 모델 및 환경을 복원한 별도 작업 폴더에서 전체 테스트 및 GPU 학습 재현을 실시한 다음 수치를 비교한다. 비공개 저장소이므로 교수님에게 읽기 권한 부여 또는 지정 제출 방식 확인이 필요하다.

현재 제출물은 부분 재현 확인 상태다. 전체 코드·데이터 완비 및 재현 완료, 교수님 제출 확인을 주장하지 않는다.

## 수정 발표자료

2026-12-12 당시 45장 PPTX 경량 사본을 사용했다는 역사적 기록이다. 현재 제출용 PPTX는 [48장 최종 발표자료](../presentation/AI_CASE_FILE_최종.pptx)이며, 과거 경량본 링크는 현재 제출 자료를 가리키지 않는다.

## 원본 백업 재확인 (2026-12-12)

12월 9일 V4-R4-Final-Recovery-V1 원본 백업 5종을 재첨부받아 ZIP 내부 CRC 검사와 당시 SHA-256 기록을 대조했다. 5/5 일치, 압축 오류 없음. 내부 파일 수는 SOURCE_SNAPSHOT 275, RESEARCH_EVIDENCE 98, RUNTIME_RESOURCES 38, ORIGINAL_CASE_RESOURCES 5, REPRODUCIBILITY 8이다. 기존 [제출 소스 매니페스트](source_manifest.json)의 source_archive_sha256은 재첨부한 SOURCE_SNAPSHOT과 일치한다. 원본 백업은 비공개 연구 보존용이므로 중복 ZIP 전체를 재등록하지 않았다.

위 5종 백업에는 실제 최종 train/dev/test JSONL 및 토큰화 데이터가 포함되지 않았다. 이후 별도 발표 증빙 백업에서 V1·V2 최종 검수본을 회수했다. 런타임 ZIP의 JSONL은 GPU 메모리 측정 로그이며 학습 데이터가 아니다. 모델 가중치와 V3 전체 원본 전처리 구현 역시 확보되지 않았다. 학교 서버의 실제 원본을 추가 회수하고 검증해야 한다. 이번 검사는 백업 무결성 확인이며 모델 학습 또는 게임 실행 검증이 아니다.

## V1/V2 최종 검수 데이터 등록 (2026-12-12)

[등록 커밋 c4d4dbe](https://github.com/jun5007/AI-CASE-FILE/commit/c4d4dbe7a697c7496dd8e175319165aa2069694f): [V1 144개](../datasets/v1_reviewed), [V2 186개](../datasets/v2_reviewed), 매니페스트 2개. 원격 JSONL 5개 SHA-256 및 행 수가 기존 기대값과 모두 일치하고 330개 레코드 JSON 파싱 성공. 독립적인 데이터 공유 적합성 및 전체 학습 재현 검증은 별도 과제다. 토큰화 파일·V3 원본 전처리·가중치·누락 평가 자료는 추가 확보 필요.

## 11월 26일 백업 추가 복원 (2026-12-12)

- [벤치마크 원본 7개](../source/benchmarks)는 이전 소스 ZIP과 별도 등록이다. 해당 ZIP을 새 작업 폴더에 복원한 뒤 이 7개를 `source/benchmarks/`에 추가 복사한다. [원본 해시 및 테스트 결과](../reproducibility/recovered_benchmarks_manifest.json).
- 2026-12-12: 11월 26일 백업의 원본 벤치마크 JSON 7개 복원 후 임시 복원 사본에서 전체 pytest 429개 재실행 결과 427 통과 / 2 실패(28.16초). 이전 실패 중 벤치마크 누락 관련 33개는 별도 재실행에서도 모두 통과(13.30초). 남은 실패 원인은 원본 파일 2개 누락이며 전체 최신 LLM 게임 실행 및 GPU 재학습 성공을 의미하지 않는다.
- [탐정·용의자 평가 질문 각 100개](../research/evaluation_inputs)를 원본 그대로 등록했다. 나머지 비공개 응답·평가 기록 8개는 별도 보존하며 [인벤토리](../research/evaluation_backup_inventory.json)에 개수 및 SHA-256을 기록했다. 인벤토리는 원문 등록 또는 새 모델 평가를 의미하지 않는다.
