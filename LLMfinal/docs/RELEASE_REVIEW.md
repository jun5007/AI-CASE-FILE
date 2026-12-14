# 재현성 및 공개 점검

## Current submission status (2026-12-14)

The V3 tokenized data and maps were added in commit f16ef73 and removed from the current submission tree on 2026-12-14. The old private history still contains them. This does not establish redistribution permission. The provider's official FAQ restricts redistribution of original and simply processed data: https://aihub.or.kr/aihubnews/faq/list.do . A separate permission review for tokenized data and maps is required. Do not make the repository public before this review and review of personal information, images, private source and all Git history. Deleting files in a new commit alone does not remove them from history.

This document preserves historical release review records.
The private submission now contains recovered source,
fictional case resources, trained adapters, V1/V2 datasets,
and original experiment evidence.

Public release is not approved.
See [current submission guide](../README.md).

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


- 원본 백업 분류: PRIVATE_RESEARCH_BACKUP. `public_release_approved=false`, 모델 가중치 미포함.
- ZIP 5개 SHA256과 CRC 재검증 통과. 424개 ZIP 항목(디렉터리 포함 가능), 총 10,284,016 bytes.
- 소스 스냅샷의 Python 231개를 AST parse: 오류 0. 실행 테스트가 아니다.
- 원본 audit: 정적 필수 파일 117개 누락 0, 동적 참조 73개 중 직접 매칭 15개. 재현 실행 미검증.
- 원본에서 possible_credential로 차단된 테스트 1개는 포함되지 않았다. 임의 복원하지 않았다.
- 추가 예비 패턴 검사: 명시적 private key / 알려진 토큰 형식 / 단순 하드코딩 자격증명 문자열 패턴 탐지 0; 원본 서버 경로 패턴 11개 파일에서 탐지. 이 검사만으로 안전성을 보증하지 않는다.
- 원본 모델 구성/가중치, 데이터셋 라이선스 및 외부 자산 권리 검토 미완료. 모델 가중치·원본 데이터·사건 정답·이미지·private JSON·기존 README(사건 관련 상세 포함) 제외.
- 검토 패키지는 Python 및 UI 소스 원형을 유지하며 서버 경로가 포함된 코드는 수정하지 않았다. 비공개 검토용이다. 공개용으로 업로드하지 않는다.
- 원본 requirements는 참고용으로 유지. 환경 설치, API 호출, 전체 테스트 재실행 및 모델 재학습은 수행하지 않았다.
- 공개 전: 경로 일반화, 비공개 상수·스포일러 제거, 샘플 사건 제작, 라이선스 확인, 의존성·테스트 재검증, 가중치 취득 절차 문서화, 사용자 승인, 새 GitHub 저장소 생성 및 원격 SHA 확인.


## 발표 자료 공개 검토 (2026-12-11)

- 사용자 제공 PPT 41장 직접 열람 후 45장 수정본 제작. 원본 PPT의 학번·사건 정답·보고서 및 영상은 공개 패키지에서 제외.
- 게임 UI/학습 그래프 5개를 실제 PPT 내 그림에서 추출하여 `docs/images`에 추가했다. 자산 라이선스 및 화면 공개 권한이 확인되기 전까지 비공개 검토 전용이다. 원본 화면을 새 게임의 실제 실행 화면으로 주장하지 않는다.
- 데이터·모델 가중치 및 서버 경로 최종 검토는 미완료. GitHub 등록을 위해 비공개 검토 저장소에 선별 업로드한다. 원격 검증은 별도 수행한다.


## 2026-12-11 추가 등록 및 검증

위의 미등록 표기는 초기 로컬 검토 단계의 역사적 기록이다. 현재 GitHub는 비공개 저장소에 문서·기본 소스·보고서 및 선별 증빙을 등록했다. 이번에 학습 코드 3개(서버 경로 일반화), 런타임 모듈 7개(선별 발췌), 원본 로그 집계/설정 15개, 재현 안내를 추가했다. [원본/사본 해시](../research/source_manifest.json) 및 [실행 점검](../GETTING_STARTED.md) 참조. 원본 사건·정답, 원본 데이터, 모델 가중치, 서버 설정, 응답 원문, 완전한 배포 파일은 등록하지 않았다. 개인정보·권리 검토 및 완전한 재현은 미완료이며 공개 전환은 승인하지 않는다.
