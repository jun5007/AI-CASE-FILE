# AI CASE FILE 연구개발 최종보고서

- [제출용 PDF (14쪽)](AI_CASE_FILE_Final_Report.pdf)
- [편집 가능한 Word 원본](AI_CASE_FILE_Final_Report.docx)
- [보고서 생성 코드](build_report.py)

작성일: 2026-12-11. 연구 기록 기준: 2026-12-09, V4-R4-Final-Recovery-V1. 보고서의 사진은 Ultimate 발표 자료에서 추출한 실제 UI이며 최신 버전 신규 촬영으로 해석하지 않습니다. 독립 의미 품질 검증 및 전체 실행 재현은 미완료입니다.

## 다시 생성하기

저장소 루트에서 Python 환경에 `python-docx` 및 `Pillow`를 설치하고 아래 명령을 실행합니다. `docs/images/`의 기존 이미지 5개가 필요합니다. 나눔고딕 글꼴을 사용하며, PDF는 Word 또는 LibreOffice에서 변환합니다. 환경에 따라 페이지 배치가 달라질 수 있습니다.

```bash
python -m pip install python-docx Pillow
python docs/report/build_report.py . docs/report/AI_CASE_FILE_Final_Report.docx
```

## 원본 무결성

| 파일 | SHA-256 |
|---|---|
| Word | `e2a3d1c6cb378a7b2db1927b6167ee621b8060e9723201acda4c816fa4459ec4` |
| PDF | `0f042632e778ad7eb6cd8e10714329e9a8e67efd623a01f7ca60ea590a898f5c` |
| 생성 코드 | `cb67cce471af5c007165972f02d5d95dea1c31f2816d8fd739b9763ecf6de4ed` |

비공개 검토 전용입니다. 공개 권한이 확인되지 않은 이미지, 학습 원문 및 학번 등 개인정보를 공개할 때는 별도 검토가 필요합니다.
