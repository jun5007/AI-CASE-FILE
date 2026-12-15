# 시작하기 — AI CASE FILE

이 저장소의 공식 실행·검토 안내는 **[LLMfinal/GETTING_STARTED.md](LLMfinal/GETTING_STARTED.md)** 입니다. 최종 제출 파일과 재현 절차는 해당 문서를 기준으로 확인하세요.

## 최종 제출 자료

- [최종 결과보고서 Word](LLMfinal/docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx)
- [최종 발표자료 48장](LLMfinal/presentation/AI_CASE_FILE_최종.pptx)
- [전체 제출 안내](LLMfinal/README.md)
- [모델 파일 및 다운로드 안내](LLMfinal/models/README.md)
- [QLoRA 학습 재현 안내](LLMfinal/training/TRAINING_REPRODUCTION.md)

## 빠른 파일 검사

저장소 루트에서 Python 3.12 환경을 준비한 뒤 실행합니다.

```bash
python LLMfinal/reproducibility/check_submission.py --metadata-only
```

이 명령은 제출 파일 구조·기록된 해시 메타데이터·내부 링크·PPTX/DOCX 구조를 점검합니다. 실제 모델 추론, GPU 학습, 전체 게임 플레이 또는 데이터 이용 권한을 검증하는 명령은 아닙니다.

## 실행 단계 구분

| 목적 | 안내 |
|---|---|
| 보고서·발표자료 열람 | GitHub의 `LLMfinal/` 폴더 |
| 제출 파일 정적 검사 | 위 `check_submission.py` 명령 |
| GPU 없는 규칙 기반 체험 | [최종 시작 가이드](LLMfinal/GETTING_STARTED.md#3-cpu-규칙-기반-게임-체험) |
| 실제 LLM·RAG·VLM 게임 | [Linux NVIDIA GPU 실행 안내](LLMfinal/GETTING_STARTED.md#4-실제-llmragvlm-게임-실행-linux-nvidia-gpu) |
| QLoRA 재학습 | [학습 재현 가이드](LLMfinal/training/TRAINING_REPRODUCTION.md) |

CPU 체험은 실제 LLM/VLM 추론이 아닌 규칙 기반 데모입니다. 실제 AI 추론에는 별도 기반 모델과 GPU 환경이 필요합니다.

## 공개 범위 주의

현재 GitHub 저장소는 **Public**입니다. 저장소 안의 `private/` 디렉터리는 폴더명일 뿐 접근 제한을 제공하지 않습니다. 모든 추적 파일은 공개 열람 대상이므로, 민감 자료·재배포 권한이 확인되지 않은 데이터가 포함되어서는 안 됩니다. 현재 공개 범위와 미해결 항목은 [공개 저장소 검토](LLMfinal/docs/RELEASE_REVIEW.md) 및 [공개 안전성 감사](LLMfinal/docs/PUBLIC_RELEASE_AUDIT_20261215.md)를 확인하세요.

채점·제출 기준 파일은 `LLMfinal/`이며, 저장소 최상위의 과거 개발 자료는 공식 실행 절차의 기준이 아닙니다.
