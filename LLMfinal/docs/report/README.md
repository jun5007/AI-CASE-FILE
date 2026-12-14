# AI CASE FILE 최종 결과보고서

**[최신 결과보고서 (2026-12-14, Markdown)](FINAL_REPORT_20261214.md)**

12월 13일 학교 서버 실제 모델 및 pytest 결과, V3 복원 기록, 12월 14일 독립 Windows CPU 검증 및 최종 제출 구성과 한계를 포함한 최신 본문이다.

## 12월 14일 최종 편집본 (PDF / Word)

최종 10쪽 편집본은 학교 서버 실제 모델 로그와 기존 Ultimate 발표 화면을 구분하고, 노트북 사진 6장에는 학교 서버 학습 모델 미사용을 명시한다. RAG 성능은 실측값으로 그린 흑백 그래프, 나머지는 일반적인 연구보고서 표와 서술형 문단으로 구성한다. 학번을 유지한 교수님 제출용 사본은 로컬로 보존한다.

- [최신 최종 결과보고서 PDF (10쪽)](AI_CASE_FILE_Report_20261214_Public_Final.pdf)
- [최신 최종 결과보고서 Word](AI_CASE_FILE_Report_20261214_Public_Final.docx)

학번을 제거한 편집본이다. [파일 SHA-256](final_report_20261214_manifest.json). 저장소 전체의 공개 권한 검토는 별개이다.

## 기존 보고서 (12월 11일, 역사적 기록)

- [학번 제거 기록 PDF (14쪽)](AI_CASE_FILE_Final_Report.pdf)
- [학번 제거 Word 사본](AI_CASE_FILE_Final_Report.docx)
- [보고서 생성 코드](build_report.py)

작성일: 2026-12-11. 연구 기록 기준: 2026-12-09, V4-R4-Final-Recovery-V1. 원본 보고서의 사진은 Ultimate 발표 자료에서 추출한 실제 UI였으나 공개 검토본에서는 대체 화면으로 교체했으며 최신 버전 신규 촬영으로 해석하지 않습니다. 독립 의미 품질 검증 및 전체 실행 재현은 미완료입니다.

## 이전 보고서 다시 생성하기

기존 PDF·Word를 덮어쓰지 않도록 출력 경로를 별도로 지정한다. 생성 코드는 12월 11일 원본 보고서용이며 최신 Markdown 본문을 자동 변환하는 도구는 아니다.

저장소의 LLMfinal 폴더에서 Python 환경에 `python-docx` 및 `Pillow`를 설치하고 아래 명령을 실행합니다. `docs/images/`의 기존 이미지 5개가 필요합니다. 나눔고딕 글꼴을 사용하며, PDF는 Word 또는 LibreOffice에서 변환합니다. 환경에 따라 페이지 배치가 달라질 수 있습니다.

```bash
python -m pip install python-docx Pillow
python docs/report/build_report.py . /path/to/new_report.docx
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
