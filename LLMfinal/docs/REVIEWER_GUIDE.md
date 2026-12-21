# Technical Reviewer Guide — AI CASE FILE

상태 기준: 2026-12-21  
이 문서는 교수, AI/ML 연구자, 소프트웨어 엔지니어 및 채용 담당자가 저장소를 빠르게 검토할 수 있도록 코드·실험·실행 근거를 연결한다.

## 1. 5분 검토 경로

| 순서 | 자료 | 확인할 내용 |
|---:|---|---|
| 1 | [프로젝트 README](../README.md) | 문제 정의, 기술 구성, 실험 요약, 공개 범위 |
| 2 | [아키텍처](ARCHITECTURE.md) | CPU 코어와 최종 LLM/VLM 런타임의 차이, 데이터·신뢰 경계 |
| 2-1 | [최종 GPU 런타임 코드 감사](FINAL_RUNTIME_CODE_AUDIT_20261221.md) | 동시성, VLM 실행 구조, CI 공백, 운영 위험과 수정 순서 |
| 2-2 | [상주 Qwen3-VL 워커 구현 메모](RESIDENT_VLM_WORKER_20261221.md) | 공유 모델 프로세스, bounded FIFO 큐, OCR 프로필, 종료·오류 처리와 검증 범위 |
| 2-3 | [Linux/NVIDIA GPU 스모크 테스트](GPU_RUNTIME_VALIDATION_20261221.md) | 실제 GPU에서 3개 요청 프로필, 동일 PID, GPU 메모리, 프로세스 종료·잠금 해제를 확인하는 실행 절차 |

| 2-4 | [최종 게임 런타임 수용 체크리스트](FINAL_GAME_RUNTIME_ACCEPTANCE_20261221.md) | GPU 스모크 이후 실제 브라우저 게임의 증거 조사, OCR, 대화, 보고서·판정, 동시성, 종료까지 검증하는 절차 |
| 3 | [최종 결과보고서](report/AI_CASE_FILE_Report_20261215_Public_Final.docx) | 설계 선택, 실험 결과, 실패 사례와 한계 |
| 4 | [실험 기록](EXPERIMENTS.md) | QLoRA, RAG, Memory, Judge 평가의 표본 및 해석 범위 |
| 5 | [AI 도구 활용·기여 범위](AI_USAGE_AND_CONTRIBUTIONS.md) | 사용자 기여와 AI 도구 보조 범위 |

## 2. 핵심 코드 위치

| 검토 주제 | 파일 | 검토 질문 |
|---|---|---|
| 결정론적 사건 엔진 | `source/src/ai_case_file/engine.py` | 발견한 증거와 제출한 증거를 어떻게 구분하는가? |
| 사실·시간 검증 | `source/src/ai_case_file/evidence_grounding.py` | 생성 모델의 시간·행위 주장을 어떤 규칙으로 제한하는가? |
| RAG 선택 검증 | `source/src/ai_case_file/rag_adapter.py` | 검색 결과가 발견한 증거 범위를 벗어나지 않는가? |
| Adaptive RAG | `private/vlm_integration/adaptive_rag.py` | Sparse 실패 시 Dense fallback을 어떻게 선택하는가? |
| 최종 복구 통합 | `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py` | 어떤 통합 버전과 복구 패치를 실제 진입점으로 사용하는가? |
| 관찰 메모리 | `private/vlm_integration/investigation_memory.py` | VLM 관찰을 검증된 사실과 어떻게 구분하는가? |
| 독립 Judge | `source/src/ai_case_file/judge.py` | Judge가 점수 또는 사건 판정을 변경할 수 있는가? |
| 진실 공개 제한 | `private/vlm_integration/verdict_security.py` | 사건 진실·타임라인 응답이 어떤 verdict 조건에 종속되는가? |

최종 런타임은 위 파일 하나만으로 단독 실행되지 않는다. 의존성·실행 순서는 [RUNTIME_FILE_MAP](../private/RUNTIME_FILE_MAP.md)과 [GETTING_STARTED](../GETTING_STARTED.md)를 따른다.

## 3. 실행해 볼 수 있는 범위

### 제출 파일과 기록 검사

저장소 루트에서:

```bash
python LLMfinal/reproducibility/check_submission.py --metadata-only
```

이 검사는 파일·메타데이터·기록 결과의 정합성을 보는 정적 검사다. 실제 LLM/VLM 추론이나 GPU 런타임 검증은 아니다.

### CPU 규칙 기반 체험

Python 3.12 환경을 권장한다.

Windows PowerShell:

```powershell
py -3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$env:USERPROFILE\AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

Linux:

```bash
python3.12 LLMfinal/reproducibility/run_cpu_review.py --work-dir "$HOME/AI_CASE_FILE_CPU_REVIEW" --mode both --full
```

이 체험은 실제 Qwen 모델을 호출하지 않는 규칙 기반 경로다.

### 공개 CPU 코어 테스트

```bash
cd LLMfinal/source
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
```

GitHub Actions도 정적 제출 검사와 이 CPU 테스트 job을 별도로 실행한다. 최신 결과는 [Actions](https://github.com/jun5007/AI-CASE-FILE/actions)에서 확인한다.

## 4. 실험 수치 해석 시 주의점

- **QLoRA V1:** 별도 시험 24개에서 Assistant NLL이 3.17099에서 0.65851로 낮아진 기록이다. 참조 답변의 다음 토큰 예측 개선이지, 추리 정확도 향상 자체를 증명하지 않는다.
- **Adaptive RAG:** 신규 평가 20문항 중 관련 질문 16개에서 Recall@3 0.84375, MRR@3 0.82292가 기록되어 있다. 단일 사건의 소규모 평가이며 일반적인 우월성을 보장하지 않는다.
- **Persona 구분:** Base/V1/V2가 각각 5/15, 4/15, 6/15로 기록되어 있다. 파인튜닝만으로 인물 구분을 충분히 확보했다고 주장하지 않는다.
- **VLM:** 이미지 관찰은 실행 성공 기록과 의미적 정확도를 구분한다. 관찰 데이터는 확정 증거·정답 판정 권한을 갖지 않는다.
- 서로 다른 질문군·모델 버전·평가 방식을 하나의 정확도나 통합 점수로 합산하지 않는다.

원본 근거 및 현재 공개 가능 범위는 [보존 실험 매니페스트](../research/verified_originals/manifest.json), [데이터 카드](../datasets/DATA_CARD.md), [공개 저장소 검토](RELEASE_REVIEW.md)를 확인한다.

## 5. 현재 확인된 한계와 다음 엔지니어링 과제

| 우선순위 | 과제 | 필요한 검증 |
|---|---|---|
| P0 | 최종 Linux GPU 런타임 종단 간 재현 | 새 Ubuntu/NVIDIA 환경에서 설치, 모델 로드, 심문, RAG, VLM, 보고서/판정까지 새로 실행 |
| P1 | 최종 런타임 전용 smoke/integration CI | 실제 모델 대신 계약을 만족하는 mock을 사용하되 최종 진입점·worker 연결과 API 흐름을 자동 검사 |
| P1 | 런타임 의존성 최소화 | `prepare_runtime.py`의 광범위 복사 대신 최종 import·동적 경로 의존성 폐쇄를 검증한 allowlist 생성 |
| P1 | 사건 정답 공개 정책 결정 | Public 저장소의 `source/cases/private/` 정답 파일은 소스 열람으로 확인 가능하다. 공개 포트폴리오/데모와 비공개 서비스의 위협 모델을 분리 |
| P1 | V1/V2 문장 출처 및 모델 출력 누출 검토 | 출처·권리 검토, 원문 중복 및 memorization 검사, 외부 데이터 정책 확인 |
| P2 | Persona·Judge 의미 품질의 독립 평가 | 블라인드 평가자, 사전 정의된 rubric, 사건 단위 분리, 평가자 간 일치도 보고 |
| P2 | 모델·환경 고정 정보 강화 | 기반 모델 revision, 실제 다운로드 SHA-256, CUDA/driver/library 조합을 새 환경에서 재검증 |

이 표는 다음 작업 제안이며, 완료된 기능이나 통과한 테스트를 뜻하지 않는다.

## 6. 면접에서 설명할 핵심

이 프로젝트의 핵심 설계 문제는 “LLM에게 사건 정답을 맡기는 것”이 아니라 “자유로운 대화를 제공하면서도 사실·증거·판정의 권한을 생성 모델에서 분리하는 것”이다.

설명할 때는 다음 세 가지를 중심으로 이야기하는 것이 좋다.

1. **왜 하이브리드 구조인가?** 자연스러운 대화·이미지 관찰에는 생성 모델이 유용하지만, 증거 해금과 최종 판정은 재현 가능한 서버 규칙이 필요하다.
2. **어떤 실패를 확인했는가?** Persona 구분은 기대만큼 개선되지 않았고, VLM 관찰을 사실로 승격하면 안 되며, 검색 결과와 모델 생성 응답은 별도 검증이 필요했다.
3. **다음에 무엇을 검증할 것인가?** 독립 GPU 환경의 전체 재현, 최종 런타임 CI, 데이터 출처·누출 점검, 사람 대상 의미 품질 평가다.

**과장하지 않을 표현:** “완전한 자율 추리 AI”, “사람 수준의 추론”, “GPU 전체 재현 완료”, “검증된 실제 서비스 성능”. 저장소가 뒷받침하는 범위에서 “프로토타입”, “소규모 실험”, “기록된 테스트”, “조건부 재현”이라는 표현을 사용한다.
