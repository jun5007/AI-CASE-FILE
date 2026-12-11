from __future__ import annotations

import json
import os

from ai_case_file.engine import InvestigationEngine
from ai_case_file.evaluation import ReasoningEvaluator
from ai_case_file.llm import GenerativeAssistant
from ai_case_file.reasoning_feedback import ReasoningFeedbackService
from ai_case_file.repository import load_case

from run_feedback_comparison import load_specs, make_request
from run_short_mentor_experiment import CLAIM, DISCOVERED


def token_count(tokenizer, messages: list[dict[str, str]]) -> tuple[int, int]:
    rendered = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    return len(rendered), len(tokenizer(rendered).input_ids)


def main() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    from transformers import AutoTokenizer

    case = load_case("ai-lab-secret")
    session = InvestigationEngine().create_session(case)
    session.discovered_evidence = list(DISCOVERED)
    assistant = GenerativeAssistant()
    tokenizer = AutoTokenizer.from_pretrained(
        assistant.model_id, local_files_only=True
    )

    broad = assistant.build_prompt(CLAIM, session, case, mentor=True)
    short = assistant.build_mentor_question_prompt(CLAIM, session, case)

    spec = next(item for item in load_specs() if item["id"] == "valid_complete")
    report = make_request(spec)
    feedback_session = InvestigationEngine().create_session(case)
    feedback_session.discovered_evidence = list(spec["discovered_evidence"])
    evaluation = ReasoningEvaluator().evaluate(
        report, feedback_session, case
    )
    feedback = ReasoningFeedbackService(assistant).build_prompt(
        report, feedback_session, case, evaluation
    )

    results = {}
    for name, messages in (
        ("stage_004_structured_feedback", feedback),
        ("existing_broad_mentor", broad),
        ("stage_005_short_question", short),
    ):
        characters, tokens = token_count(tokenizer, messages)
        results[name] = {
            "characters": characters,
            "input_tokens": tokens,
        }
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
