# LLMfinal 기말 제출 점검 (2026-12-12)

교수님 지정 폴더는 대소문자까지 정확히 LLMfinal이다. 이 저장소는 비공개 채점 검토용이며, 공개 배포 승인을 의미하지 않는다. 다른 사람에게 무단으로 공유하지 않는다.

## 코드 및 데이터

- [전체 소스 스냅샷과 자체 제작 가상 사건 데이터](AI_CASE_FILE_source_and_fictional_case.zip): 원본 Python 231개를 포함한 264개 파일, Python AST 검사 231/231 성공. [개별 SHA-256](source_manifest.json). 감사 경로 메타데이터 및 PNG 5개는 ZIP에서 제외했으며 PNG는 별도 원본 파일로 등록했다. 원본 서버 절대경로를 포함한 일부 스크립트는 학교 서버 구조를 전제로 하므로 별도 환경 설정이 필요하다.
- [직접 열람용 코드](../source), [원본 사건 JSON](../source/cases), [원본 이미지 5개](../source/static/assets), [학습 코드](../training), [데이터 카드](../datasets/DATA_CARD.md), [연구 증빙](../research), [최종보고서](../docs/report).
- 압축을 새로운 빈 작업 폴더에서 풀어 원본 구조를 복원한다. `source/cases/private`가 프로젝트 루트의 `private/`를 참조하도록 연결하거나 해당 사건 JSON 3개를 복사한다. PNG 5개는 저장소의 `source/static/assets/`에서 그대로 복사한다. 기존 서버 파일에 덮어쓰지 않는다.
- 2026-12-12 실제 복원 사본에서 `cd source && python -m pytest -q tests --disable-warnings --tb=short` 실행: 429개 중 394 통과 / 35 실패(누락된 평가 fixture 및 보존 결과 파일). 이는 전체 최신 LLM 실행 또는 GPU 재학습 성공을 의미하지 않는다.

## 학교 서버에서 확보해야 할 자료

- V1·V2 최종 검수 학습/검증/시험 데이터와 토큰화 파일, V3 최종 전처리 전체 코드 및 토큰화 파일, 데이터별 해시.
- 원래 사용한 모델/토크나이저 리비전 및 LoRA 어댑터 가중치, 서버 전용 증거 이미지와 추가 런타임 리소스.
- 누락 테스트 입력: `source/benchmarks/mentor_cases.json`, `source/cases/private/ai-lab-secret.logical-validation.json`, `source/benchmarks/stage011f_grounding_cases.json`, `source/benchmarks/stage012b_judge_cases.json`, `source/benchmarks/stage013b_vlm_cases.json`, `source/artifacts/stage013b_gemini_results.json` 등. 서버의 실제 파일로 확보하며 임의 대체하지 않는다.
- [AI Hub 공식 출처 및 이용 제한](../docs/DATASET.md): 원문·가공본은 재배포 허가 없이 GitHub에 넣지 않는다. 교수님과 허용된 데이터 열람/재현 방식을 확인해야 한다.
- 모델 및 환경을 복원한 별도 작업 폴더에서 전체 테스트 및 GPU 학습 재현을 실시한 다음 수치를 비교한다. 비공개 저장소이므로 교수님에게 읽기 권한 부여 또는 지정 제출 방식 확인이 필요하다.

현재 제출물은 부분 재현 확인 상태다. 전체 코드·데이터 완비 및 재현 완료, 교수님 제출 확인을 주장하지 않는다.

## 수정 발표자료

[45장 PPTX 경량 사본](../presentation/AI_CASE_FILE_Final_Presentation_compact.pptx)을 등록했다. 슬라이드 본문과 25초 시연 영상은 포함하고 미디어 압축을 적용했다. 고화질 원본과 재생 검증은 별도 보존/확인한다.
