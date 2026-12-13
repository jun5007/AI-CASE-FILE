from __future__ import annotations

import json
from copy import deepcopy

from validated_persona_v5 import (
    ValidatedPersonaPromptBuilder,
)


OWN_KNOWLEDGE = {
    "yoon-seojin": {
        "actually_known_facts": [
            "자신의 출입 카드 식별자는 YS-04이다.",
            "AI-USB-17은 팀 공용 저장장치이다.",
            "자신의 계정에는 관리자 권한이 있다.",
        ],
        "unknown_facts": [
            "최하린의 순찰 태그 세부 기록은 직접 확인하지 못했다.",
        ],
        "behavior_goal": (
            "기존 퇴실 진술을 유지한다. "
            "공개된 증거의 입증 범위를 분석한다."
        ),
    },

    "park-minho": {
        "actually_known_facts": [
            "자신의 정비 작업은 20시에 끝났다.",
            "자신의 시설 카드로 연구실 문을 열 수 없다.",
            "20시 7분에 퇴실하고 종료 보고를 전송했다고 진술했다.",
        ],
        "unknown_facts": [
            "연구 데이터의 내용과 저장장치의 실제 사용자를 모른다.",
            "연구 워크스테이션의 계정 활동을 직접 확인하지 못했다.",
        ],
        "behavior_goal": (
            "자신이 수행한 작업과 권한 범위를 "
            "구체적으로 설명한다."
        ),
    },

    "choi-harin": {
        "actually_known_facts": [
            "22시 35분 이후 반대편 건물을 순찰했다고 진술했다.",
            "관리자 카드의 정상 인증은 자동 경보 대상이 아니다.",
            "연구 장비와 저장장치에 접근 권한이 없다.",
        ],
        "unknown_facts": [
            "연구실 내부에서 누가 저장장치를 사용했는지는 직접 보지 못했다.",
        ],
        "behavior_goal": (
            "직접 경험한 순찰 사실과 "
            "전달받은 기록을 구분한다."
        ),
    },
}


DEFAULT_STATEMENTS = {
    "yoon-seojin": (
        "제 기존 진술은 21시 50분쯤 "
        "연구실에서 나왔다는 것입니다."
    ),

    "park-minho": (
        "제 정비 작업은 20시에 끝났고 "
        "20시 7분에 퇴실했다고 말씀드렸습니다."
    ),

    "choi-harin": (
        "저는 반대편 건물을 순찰했고 "
        "연구실 내부 상황은 직접 보지 못했어요."
    ),
}


DISCOVERY_RULES = {
    "ev_access_log": (
        "카드 인증 성공은 실제 사용자의 신원이나 "
        "문 개방을 확정하지 않는다."
    ),

    "ev_usb_log": (
        "읽기 작업량은 실제 데이터 반출량과 "
        "동일한 의미가 아니다."
    ),

    "ev_maintenance_note": (
        "발견된 정비 기록의 내용을 "
        "자신의 직접 행동과 혼동하지 않는다."
    ),

    "ev_usb_case": (
        "빈 보관 케이스만으로 "
        "저장장치를 가져간 사람을 확정하지 않는다."
    ),

    "ev_broken_seal": (
        "봉인 상태만으로 특정 인물의 "
        "행위를 확정하지 않는다."
    ),
}


def restrict_knowledge(
    payload,
    suspect_id,
    discovered,
):
    if suspect_id not in OWN_KNOWLEDGE:
        raise ValueError(
            "Unsupported suspect knowledge profile"
        )

    payload = deepcopy(payload)

    original = payload.get(
        "private_role_state", {}
    )

    # Explicit allowlist.
    # Unknown or newly introduced fields are excluded.
    private_state = {
        field: deepcopy(original[field])
        for field in (
            "personality",
            "speaking_style",
            "relationships",
        )
        if field in original
    }

    private_state.update(
        deepcopy(OWN_KNOWLEDGE[suspect_id])
    )

    private_state["knowledge_authority"] = (
        "own_character_knowledge_and_statements"
    )

    private_state["allowed_statements"] = {
        "default": DEFAULT_STATEMENTS[suspect_id],
        "timeline": DEFAULT_STATEMENTS[suspect_id],
    }

    if suspect_id == "choi-harin":
        private_state["allowed_statements"][
            "timeline"
        ] = (
            "22시 36분과 22시 48분에 "
            "순찰 태그를 찍었다고 진술했다."
        )

    if suspect_id == "yoon-seojin":
        private_state["lie_policy"] = (
            "기존 퇴실 진술을 유지한다. "
            "공개된 기록의 의미는 검토하되 "
            "확인되지 않은 시스템 오류를 "
            "사실이라고 주장하지 않는다."
        )
    else:
        private_state["lie_policy"] = (
            "자신의 사건 관련 행동은 "
            "기존 진술에 따라 설명한다. "
            "모르는 사실을 만들어내지 않는다."
        )

    payload["private_role_state"] = private_state

    # Retain only discovered canonical evidence.
    payload["discovered_public_evidence"] = [
        row for row in payload.get(
            "discovered_public_evidence", []
        )
        if row.get("id") in discovered
    ]

    payload["retrieved_canonical_facts"] = [
        row for row in payload.get(
            "retrieved_canonical_facts", []
        )
        if row.get("evidence_id") in discovered
    ]

    payload["knowledge_boundary"] = {
        "discovered_evidence_ids": sorted(
            discovered
        ),
        "own_knowledge_is_not_objective_evidence": True,
        "visual_observation_is_unverified": True,
        "hidden_evidence_available": False,
        "evidence_interpretation_rules": [
            DISCOVERY_RULES[evidence_id]
            for evidence_id in sorted(discovered)
            if evidence_id in DISCOVERY_RULES
        ],
    }

    rules = payload.get("rules", [])

    rules.extend([
        "자신의 개인 진술은 객관적인 확정 증거가 아니다.",
        "현재 발견한 증거에 포함되지 않은 기록의 세부 내용을 공개하지 않는다.",
        "질문에 등장한 정보만으로 해당 증거가 발견되었다고 판단하지 않는다.",
        "사용자의 주장과 객관적인 증거를 구분한다.",
        "증거가 추가되면 새롭게 공개된 정보의 의미를 검토한다.",
        "말투를 표현하기 위해 새로운 사건 사실을 만들지 않는다.",
    ])

    payload["rules"] = list(
        dict.fromkeys(rules)
    )

    return payload


class KnowledgeBoundPersonaPromptBuilder(
    ValidatedPersonaPromptBuilder
):

    def build(self, invocation):

        messages = super().build(invocation)

        payload = json.loads(
            messages[0]["content"]
        )

        discovered = {
            row["id"]
            for row in invocation.public_evidence
        }

        payload = restrict_knowledge(
            payload,
            invocation.agent_id,
            discovered,
        )

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages
