# 아키텍처

다음은 보존된 코드와 실험 기록을 기반으로 재구성한 개념도다. 라이브 서버 재실행으로 검증한 도식은 아니다.

```mermaid
flowchart TD
 A[Player / Web UI] --> B[FastAPI Game Session]
 B --> C[Evidence discovery and rules]
 B --> D[Role-specific dialogue]
 B --> E[VLM observation / OCR]
 D --> F[Memory and knowledge boundary]
 F --> G[Adaptive retrieval]
 G --> H[Qwen3-8B / Persona adapters]
 H --> I[Grounding and fallback]
 E --> C
 B --> J[Report validation and Judge]
```

기존 MVP: `source/src/ai_case_file/`의 engine, repository, dialogue, rag_adapter/retriever, session_persistence, judge와 static UI.

발표 전 Ultimate: `private/vlm_integration/ultimate_release_game_app.py`, `hybrid_persona_final.py`, `adaptive_rag.py`, `investigation_memory.py`, `suspect_knowledge_boundary.py` 등의 계층.

최종 복구: `private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py`가 `v4_compact_actor_game_app`과 `final_runtime_recovery_v1`을 사용한다. V2/V3 blend는 0.7/0.3으로 기록되어 있다. VLM 복구 transport, OCR, 수사관 대화 검증 등 기존 모듈에 의존한다. 실제 구동에 필요한 외부 모델 및 동적 리소스는 미포함.

원본 증거·정답과 사용자에게 보여주는 관찰/응답을 분리하고, 규칙 및 검증 정책으로 오류를 제한한다. LLM Judge와 결정론적 판정은 동일 기능으로 취급하지 않는다.


발표 PPT 10·14의 V2/V3 질문별 라우팅 구조는 역사적 버전이며 최종 복구의 V2/V3 혼합 추론 구조와 동일하지 않다. PPT 수정본 42–45에서 최종 리비전 결과를 별도로 다룬다.
