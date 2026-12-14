# AI CASE FILE 연구개발 최종보고서

- [학번 제거 기록 PDF (14쪽)](AI_CASE_FILE_Final_Report.pdf)
- [학번 제거 Word 사본](AI_CASE_FILE_Final_Report.docx)
- [보고서 생성 코드](build_report.py)

작성일: 2026-12-11. 연구 기록 기준: 2026-12-09, V4-R4-Final-Recovery-V1. 원본 보고서의 사진은 Ultimate 발표 자료에서 추출한 실제 UI였으나 공개 검토본에서는 대체 화면으로 교체했으며 최신 버전 신규 촬영으로 해석하지 않습니다. 독립 의미 품질 검증 및 전체 실행 재현은 미완료입니다.

## 다시 생성하기

저장소 루트에서 Python 환경에 `python-docx` 및 `Pillow`를 설치하고 아래 명령을 실행합니다. `docs/images/`의 기존 이미지 5개가 필요합니다. 나눔고딕 글꼴을 사용하며, PDF는 Word 또는 LibreOffice에서 변환합니다. 환경에 따라 페이지 배치가 달라질 수 있습니다.

```bash
python -m pip install python-docx Pillow
python docs/report/build_report.py . docs/report/AI_CASE_FILE_Final_Report.docx
```

## 공개 검토본 무결성

| 파일 | SHA-256 |
|---|---|
| Word | `bc72d5745e60514ad803580f78342b468853392a23199cad74a21e82d2755a7c` |
| PDF | `d34beadffc099852bb4847b193ab8f0870e912ed6d2d6afa4ff2f23f65b0d66c` |
| 생성 코드 | `d2c02bff3867f82fb72f8c00e1b1d16b9a1e152916e017dfdb60829ed5cd3dc2` |

공개 검토 사본에서 표지 학번을 제거했습니다. 원본은 로컬 제한 백업에 보존합니다. 공개 권한이 확인되지 않은 이미지, 학습 원문 및 학번 등 개인정보를 공개할 때는 별도 검토가 필요합니다.

공개 검토본의 임베디드 이미지는 권리 확인 전까지 플레이스홀더로 교체했다. 기존 실험 수치와 서술은 보존하며, 원본 보고서는 로컬 백업에 둔다.

공개 검토본의 임베디드 이미지는 권리 확인 전까지 플레이스홀더로 교체했다. 기존 실험 수치와 서술은 보존하며, 원본 보고서는 로컬 백업에 둔다.
