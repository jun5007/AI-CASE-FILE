# AI CASE FILE

VLM 기반 시각 증거 조사와 AI 수사 파트너를 결합한 인터랙티브 추리 게임 MVP입니다. 사용자는 사건 현장을 직접 클릭해 증거를 발견하고, 수사관 또는 용의자와 대화한 뒤, 발견한 증거만 인용해 범인을 지목합니다. 최종 판정은 생성 모델이 아니라 결정론적 Python 규칙 엔진이 수행합니다.

## 구현된 MVP

- 자체 사건 **사라진 AI 연구실의 비밀** 1개
- 생성형 사건 현장 이미지 1장과 키보드 접근 가능한 조사 지점
- 용의자 3명, 선행 조건을 가진 핵심 증거 5개
- 기본 rules 수사관/mentor와 선택형 Qwen2.5 생성 실험 경로
- 발견 증거, 인용 유효성, 필수 증거와 범인 지목을 모두 검사하는 규칙 엔진
- FastAPI JSON API와 반응형 단일 페이지 게임 UI
- 선택적 `SmolVLM-256M-Instruct` crop 관찰 및 안전한 메타데이터 fallback
- 서버 등록 이미지의 실제 crop bytes를 사용하는 관찰 전용 Vision agent 계약과 Gemini structured output 준비
- server-only solution 분리와 사전 범인 추측 비공개 판정
- 서술형 최종 수사 보고서와 정답 독립 추론 평가
- 비공개 증거 관계 rubric과 70점 결정론적 부분 점수
- 근거·모순·대안 가설을 질문하는 AI 수사 멘토
- 점수와 분리된 실험적 자연어 추론 피드백 및 엄격한 서버 검증/fallback
- 서로 다른 persona·지식·기억을 가진 세 용의자의 rules/fake 기반 자유 심문
- 실제 Gemini generateContent로 교체 가능한 opt-in 용의자 transport와 외부 호출 안전 gate
- 명시적 힌트 승인과 출력 검증을 갖춘 독립 소년 탐정 한별 provider
- 최종 보고서의 근거·논리만 분석하는 독립 비점수 LLM-as-a-Judge shadow evaluator
- project-root `.env`의 비밀값을 노출하지 않는 시작 시점 설정 loader

## 핵심 설계

```text
현장 이미지 클릭
    → 정규화 좌표와 검증된 hotspot 비교
    → 선행 증거 조건 확인
    → 세션 증거 보드 갱신
    → 대화에 공개 가능한 정보만 사용
    → 범인 + 필수 증거 + 실제 발견 인용 검사
```

VLM 출력은 관찰 보조 정보로만 취급합니다. 증거의 정체와 해금은 공개 사건 JSON, 정답은 `cases/private/*.solution.json`, 판정은 `src/ai_case_file/engine.py`가 통제하므로 시각적 환각이 판정을 바꾸지 못합니다. 공개 API는 solution과 용의자 내부 진술 원문을 반환하지 않습니다. 필수 증거가 완전하지 않으면 `culprit_correct`는 `null`입니다.

## 실행 방법

Windows PowerShell 기준입니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pip install -r requirements-vlm.txt
.\.venv\Scripts\python.exe -m uvicorn ai_case_file.main:app --app-dir src --reload
```

브라우저에서 `http://127.0.0.1:8000`을 엽니다. API 문서는 `http://127.0.0.1:8000/docs`에서 확인할 수 있습니다.

## 테스트

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
.\.venv\Scripts\python.exe -m pytest -q
```

Stage 014-A에서 rules/metadata/Judge disabled 기본 설정의 CASE 001 전체 API 플레이를 검증했습니다. 같은 탭 새로고침의 세션·보고서 draft 복원과 provider/loading 표시를 보완했고 최종 회귀는 `278 passed in 77.18s`입니다. 실제 외부 API 호출은 0회이며 브라우저 자동화는 연결 제한으로 `BROWSER_NOT_RUN`입니다. Stage 013-B TEST 02 `RESULT_NOT_RECOVERED` 기록은 그대로 유지됩니다.

## 추론 평가 계약

총 100점 구조는 유지하지만 현재 자동으로 검증 가능한 항목만 점수화합니다.

- 객관적 증거 식별: 25점
- 진술 모순 발견: 25점
- 대안 가설 검토 범위: 20점
- 자연어 논리 타당성: 30점, `NOT_EVALUATED`

따라서 API는 `verified_score / 70`을 반환하고 `overall_score`는 `null`로 유지합니다. 범인을 맞혔다는 이유만으로 높은 추론 점수를 주지 않습니다.

자연어 피드백은 핵심 주장, 확인된 근거, 근거 부족 주장과 개선 질문을 제공하지만 실험 기능입니다. LLM 출력이 발견하지 않은 evidence ID, 비공개 정보 또는 점수를 포함하면 서버가 전체 출력을 폐기합니다.

독립 Judge도 최종 제출 후에만 실행되며 제출 보고서가 인용한 발견 증거와 공개 fact만 사용합니다. Judge는 점수·판정을 만들 수 없고, 기본값은 `AI_CASE_JUDGE_PROVIDER=disabled`입니다. 상세 계약은 `docs/LLM_JUDGE_DESIGN.md`를 참고합니다.

## 실제 모델 연결

- LLM: 기본값은 rules입니다. `Qwen/Qwen2.5-0.5B-Instruct` CPU 실제 생성 경로는 선택형이며, 검증된 문장만 `mode=generative`로 채택하고 실패 시 `rules/deterministic-v1/fallback`으로 전환합니다.
- VLM: `HuggingFaceTB/SmolVLM-256M-Instruct`, 실제 사건 crop 생성 성공. 단일 관찰은 `Strap.`으로 품질이 낮았고 약 163초가 걸렸습니다.
- 기본 VLM: 프로젝트 계약에 따라 검증된 metadata fallback. 실제 VLM은 환경 변수로 명시적으로 켭니다.
- Qwen3-VL-4B-Instruct: CPU 환경에서 미실행; 학교 GPU/API 비교 후보입니다.

Stage 006은 mentor, crop observation, reasoning feedback의 provider 계약과 무네트워크 mock, 외부 호출 gate를 추가했습니다. Gemini/Groq/Cloudflare 이름을 설정해도 구현된 transport와 명시적 승인이 없으면 rules/metadata로 fail-closed 합니다. 기본 설정은 계속 rules/metadata이며 실제 키 값은 저장소에 기록하지 않습니다.

Stage 007은 최종 멀티 에이전트 기획의 기반으로 public/private 사건 v2 adapter, 역할별 최소 권한 `AgentInvocation`, 인물별 session memory, 독립 judge 실행 gate와 명시적 hint 정책을 추가했습니다. 실제 자유 심문 모델은 아직 연결하지 않았습니다.

Stage 008은 이 계약에 세 용의자의 persona와 전용 `SuspectDialogueTransport`를 연결했습니다. 기본 `rules`와 무네트워크 `fake`는 실제 LLM이 아니며 provider/model/mode로 구분됩니다. 선택한 용의자의 지식·발견 증거·최근 memory만 prompt에 사용하고 검증 실패 시 rules로 전환합니다.

Stage 009-A는 `gemini-3.5-flash-lite` 공식 REST 요청 adapter를 추가했습니다. provider 선택, 외부 호출 flag, API key, request type과 model allowlist를 모두 통과해야 네트워크 transport가 실행됩니다. fake HTTP 결과는 `mock`이며 실제 요청은 수행하지 않았습니다. 설정과 주의사항은 [Gemini 연동 가이드](docs/GEMINI_MULTI_AGENT_INTEGRATION.md)를 참고하세요.

Stage 009-B preflight는 FastAPI 시작 시 project-root `.env`를 안전하게 읽도록 보완했습니다. 기존 프로세스 환경이 우선하고 값 확장·명령 실행은 하지 않습니다. 실제 키는 Git·health·응답·로그에 노출하지 않으며 키가 존재해도 provider와 external gate가 자동 활성화되지 않습니다.

Stage 009-C는 최종 보고서 제출 뒤에만 열리는 7단계 `사건의 진실` 타임라인을 추가했습니다. Stage 010은 Gemini prompt에서 unrelated private secrets를 제외하고 실제 용의자 심문을 6회 실행했습니다. 세 persona와 동일 인물 memory가 작동했고 정답·비밀 누설은 없었지만, 경미한 사실 확장 1건과 6사례라는 한계 때문에 Gemini는 opt-in 실험 provider, rules는 기본값으로 유지합니다.

Stage 011-A는 소년 탐정 한별을 독립 provider 서비스로 분리했습니다. Python `HintPolicy`만 힌트를 승인하며, 일반 대화·가설 청취·공개 사실 응답과 명시적 힌트 경로를 구분합니다. Gemini adapter는 준비됐지만 실제 호출은 `NOT RUN`이며, 별도 승인 전까지 `AI_CASE_DETECTIVE_PROVIDER=rules`를 유지합니다. 상세 설계는 [한별 에이전트 설계](docs/DETECTIVE_AGENT_DESIGN.md)를 참고하세요.

Stage 011-B는 별도 승인 뒤 한별 Gemini를 실제 1회 호출했으나 JSON 파싱에 실패했다. 생성 출력은 채택되지 않았고 rules fallback 뒤 즉시 중단했다. 연결 안전장치는 작동했지만 자연스러움·힌트 절제·memory 품질은 평가하지 못했다.

실제 SmolVLM 모드:

```powershell
$env:AI_CASE_VLM_PROVIDER = "smolvlm"
$env:AI_CASE_VLM_LOCAL_FILES_ONLY = "true"
.\.venv\Scripts\python.exe -m uvicorn ai_case_file.main:app --app-dir src
```

실제 가중치는 저장소에 포함하지 않습니다. 전체 결과와 정확한 PASS/FAIL/NOT RUN 구분은 [Stage 002 결과](reports/STAGE_002_RESULT.md)를 참고하세요.

## 프로젝트 구조

```text
cases/                  공개 사건 JSON과 Git 제외 server-only solution
src/ai_case_file/       FastAPI, 상태 엔진, 대화, VLM 어댑터
static/                 게임 UI와 사건 이미지
tests/                  규칙 엔진 및 API 회귀 테스트
scripts/                오프라인 모델 smoke test
docs/                   상태, 실험, 결정, 재현성과 Stage 기록
data/                   외부 데이터 관리 정책(원본은 Git 제외)
```

## 외부 자료와 공개 범위

사건 구조는 Hugging Face의 `VaidikML0508/mystery-agent-cases`를 조사해 unlock DAG, 공개 정보/정답 분리와 인용 검사를 참고했지만, 해당 데이터의 사건 내용은 복사하거나 저장소에 포함하지 않았습니다. 본 MVP 사건과 이미지는 자체 제작입니다. 자세한 검토는 [데이터셋·모델 조사](docs/research/DATASET_MODEL_REVIEW.md)를 참고하세요.

## 개발 기록

- [현재 프로젝트 상태](docs/PROJECT_STATUS.md)
- [진행 기록](docs/PROGRESS_LOG.md)
- [실험 기록](docs/EXPERIMENT_LOG.md)
- [기술 결정 기록](docs/DECISION_LOG.md)
- [재현성 정보](docs/REPRODUCIBILITY.md)
- [Git 운영 정책](docs/GIT_POLICY.md)
- [Stage 001 — MVP 구현 및 검증](docs/worklog/stage-001.md)
- [Stage 002 — 핵심 AI 기능 연결 및 보안 개선](docs/worklog/stage-002.md)
- [Stage 002 결과 보고서](reports/STAGE_002_RESULT.md)
- [Stage 003 — 추론 평가 및 AI 수사 멘토](docs/worklog/stage-003.md)
- [Stage 003 결과 보고서](reports/STAGE_003_RESULT.md)
- [Stage 004 — LLM 추론 피드백 및 평가 검증](docs/worklog/stage-004.md)
- [Stage 004 결과 보고서](reports/STAGE_004_RESULT.md)
- [Stage 004 피드백 비교](reports/STAGE_004_FEEDBACK_COMPARISON.md)
- [Stage 004.1 복구 및 전체 검증](reports/STAGE_004_1_RECOVERY.md)
- [Stage 005 — 실제 LLM 수사 멘토](docs/worklog/stage-005.md)
- [Stage 005 결과 보고서](reports/STAGE_005_RESULT.md)
- [Stage 006 — 모델 전략 및 연동 준비](docs/worklog/stage-006.md)
- [Stage 006 모델 전략 보고서](reports/STAGE_006_MODEL_STRATEGY.md)
- [Stage 007 — 최종 기획 기반 재설계](docs/worklog/stage-007.md)
- [Stage 007 결과 보고서](reports/STAGE_007_RESULT.md)
- [Stage 008 — 멀티 에이전트 용의자 심문](docs/worklog/stage-008.md)
- [Stage 008 결과 보고서](reports/STAGE_008_RESULT.md)
- [멀티 에이전트 대화 설계](docs/MULTI_AGENT_DIALOGUE_DESIGN.md)
- [용의자 Persona와 Memory](docs/SUSPECT_PERSONA_AND_MEMORY.md)
- [Stage 009-A — Gemini 멀티 에이전트 어댑터](docs/worklog/stage-009-a.md)
- [Stage 009-A 결과 보고서](reports/STAGE_009_A_RESULT.md)
- [Gemini 멀티 에이전트 연동 가이드](docs/GEMINI_MULTI_AGENT_INTEGRATION.md)
- [Stage 009-B 사전 점검 기록](docs/worklog/stage-009-b-preflight.md)
- [Stage 009-B 사전 점검 보고서](reports/STAGE_009_B_PREFLIGHT.md)
- [Stage 009-C 사건의 진실 기록](docs/worklog/stage-009-c.md)
- [Stage 009-C 결과 보고서](reports/STAGE_009_C_TRUTH_TIMELINE.md)
- [Stage 010 실제 LLM 검증 기록](docs/worklog/stage-010.md)
- [Stage 010 평가 보고서](reports/STAGE_010_LLM_MULTI_AGENT_EVALUATION.md)
- [Stage 011-A 한별 에이전트 기록](docs/worklog/stage-011-a.md)
- [Stage 011-A 결과 보고서](reports/STAGE_011_A_DETECTIVE_AGENT.md)
- [Stage 011-B 실제 Gemini 평가](reports/STAGE_011_B_DETECTIVE_EVALUATION.md)
- [Stage 013-A VLM 에이전트 기록](docs/worklog/stage-013-a.md)
- [Stage 013-A 결과 보고서](reports/STAGE_013_A_VLM_AGENT.md)
- [VLM 에이전트 설계](docs/VLM_AGENT_DESIGN.md)
- [Stage 013-B 사전검증 기록](docs/worklog/stage-013-b-preflight.md)
- [Stage 013-B 평가 보고서](reports/STAGE_013_B_VLM_EVALUATION.md)
- [Stage 014-A 통합 보고서](reports/STAGE_014_A_END_TO_END_INTEGRATION.md)
- [CASE 001 전체 플레이 가이드](docs/CASE001_FULL_PLAY_TEST_GUIDE.md)
- [통합 에이전트 아키텍처](docs/INTEGRATED_AGENT_ARCHITECTURE.md)
- [한별 에이전트 설계](docs/DETECTIVE_AGENT_DESIGN.md)
- [최종 프로젝트 아키텍처](docs/FINAL_PROJECT_ARCHITECTURE.md)
- [Legacy→최종 Gap 분석](docs/LEGACY_TO_FINAL_GAP_ANALYSIS.md)
- [사건 데이터 v2 설계](docs/CASE_V2_DATA_DESIGN.md)
- [에이전트 접근·힌트 정책](docs/AGENT_ACCESS_AND_HINT_POLICY.md)

## 한계와 다음 단계

- SmolVLM 실제 추론은 성공했지만 관찰 품질과 CPU 지연이 서비스 기준에 미달합니다.
- 세션은 메모리에만 저장되므로 서버 재시작 시 초기화됩니다.
- 생성형 LLM은 선택형으로 연결됐지만 0.5B CPU 모델의 짧은 질문 품질과 지연이 기본 서비스 기준에 미달합니다.
- 자유 서술 논리 30점은 검증된 평가기가 없어 의도적으로 미평가입니다.
- Qwen 0.5B의 Stage 004 구조화 피드백은 단일 실제 사례에서 약 75초 후 불완전 JSON으로 실패했습니다.
- 최종 수사 보고서와 평가 결과는 아직 인메모리 세션에만 저장됩니다.
- 다음 단계는 Stage 013-B 고정 세트로 실제 Gemini Vision을 단일 crop부터 제한적으로 검증하는 것입니다. 추가 실제 API 호출은 별도 비용·데이터 전송 승인 전까지 수행하지 않습니다.
