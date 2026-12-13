from __future__ import annotations

import json
from copy import deepcopy

from prompt_budget_v1 import (
    PromptBudget,
    INPUT_BUDGET,
    OUTPUT_BUDGET,
    CONTEXT_SIZE,
)


class PromptBudgetV2(PromptBudget):

    def compact(self, messages, suspect_id=None):

        prepared = deepcopy(messages)

        if not prepared:
            raise ValueError("Empty prompt")

        original_tokens = self.count_tokens(
            prepared
        )

        payload = json.loads(
            prepared[0]["content"]
        )

        original_payload = deepcopy(payload)

        correction = payload.get(
            "validation_correction"
        )

        retry = isinstance(correction, dict)

        if retry:

            # Keep correction categories but replace
            # repeated correction instructions.

            correction["requirements"] = [
                "현재 질문에 직접 답한다.",
                "검증 실패 원인을 수정한다.",
                "제공된 사실과 기존 진술만 사용한다.",
                "카드 인증과 실제 입실을 구분한다.",
                "USB 계정 활동과 읽기 작업을 연결 또는 반출로 단정하지 않는다.",
                "인물의 말투를 유지하고 문장을 완결한다.",
            ]

            # The canonical facts already exist in
            # retrieved_canonical_facts.

            evidence_correction = payload.get(
                "evidence_correction"
            )

            if isinstance(
                evidence_correction, dict
            ):

                available_facts = (
                    evidence_correction.get(
                        "available_facts", []
                    )
                )

                canonical = payload.get(
                    "retrieved_canonical_facts",
                    [],
                )

                # Remove duplicate fact payloads
                # only when identical facts are
                # still present in the main context.

                if (
                    isinstance(available_facts, list)
                    and all(
                        fact in canonical
                        for fact in available_facts
                    )
                ):

                    evidence_correction.pop(
                        "available_facts",
                        None,
                    )

                    evidence_correction[
                        "use_facts_from"
                    ] = "retrieved_canonical_facts"

        # Reduce duplication between structured
        # guidance and accumulated prose rules.
        # Preserve original structured facts.

        protected = (
            "identity",
            "private_role_state",
            "structured_alibi",
            "knowledge_boundary",
            "retrieved_canonical_facts",
            "discovered_public_evidence",
            "character_relationship_context",
            "persona_style_profile",
            "evidence_grounding_v2",
            "dialogue_policy_v5",
            "dialogue_quality_v2",
            "unverified_visual_context",
            "allowed_actions",
            "conversation_context",
        )

        for field in protected:

            if field in original_payload:

                assert (
                    payload[field]
                    == original_payload[field]
                )

        prepared[0]["content"] = (
            self.serialize(payload)
        )

        record_index = len(self.records)

        try:

            compacted = super().compact(
                prepared,
                suspect_id,
            )

        finally:

            for record in self.records[
                record_index:
            ]:

                record["original_input_tokens"] = (
                    original_tokens
                )

                record["retry_request"] = retry

                record["budget_version"] = "v2"

        assert compacted[-1] == messages[-1]

        return compacted


def install_prompt_budget_v2(
    transport,
    key_file,
):

    budget = PromptBudgetV2(key_file)

    original_generate = (
        transport.generate_suspect_reply
    )

    def budgeted_generate(
        invocation,
        prompt,
        intent,
    ):

        compacted = budget.compact(
            prompt,
            invocation.agent_id,
        )

        return original_generate(
            invocation,
            compacted,
            intent,
        )

    transport.generate_suspect_reply = (
        budgeted_generate
    )

    return budget
