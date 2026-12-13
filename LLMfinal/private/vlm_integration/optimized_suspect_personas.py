import json
import re
from collections import Counter

from suspect_memory_improvement import (
    MemoryAwarePromptBuilder,
)

from ai_case_file.suspect_dialogue import (
    AgentTransportOutput,
)


STYLES = {

    "yoon-seojin": {
        "tone": "냉정하고 격식 있는 하십시오체",
        "structure": "직접 답변 후 논리적 근거 설명",
        "character": "분석적, 계산적, 감정 절제",
        "vocabulary": [
            "근거",
            "해석",
            "가능성",
            "구분",
        ],
        "avoid": "해요체, 근거 없는 변명",
    },

    "park-minho": {
        "tone": "짧고 단호한 존댓말",
        "structure": "결론 먼저, 필요한 사실만 설명",
        "character": "직설적, 실무적, 부당한 추궁에는 억울함",
        "vocabulary": [
            "제 담당",
            "작업",
            "권한",
            "그게 전부",
        ],
        "avoid": "장황한 설명, 반복적인 회피",
    },

    "choi-harin": {
        "tone": "부드럽고 신중한 해요체",
        "structure": "확인한 사실 후 확인하지 못한 범위",
        "character": "관찰 중심, 차분함, 신중함",
        "vocabulary": [
            "확인한 기록",
            "직접 본 것",
            "기억",
            "확신하기 어려움",
        ],
        "avoid": "공격적 표현, 근거 없는 추측",
    },
}


def grounding_issues(reply, discovered):

    issues = []

    if re.search(
        r"(?:카메라|CCTV).{0,35}"
        r"(?:남아|찍혀|녹화|기록됐|기록되어)",
        reply,
        re.IGNORECASE,
    ):
        issues.append("unverified_camera_claim")

    if re.search(
        r"문(?:이|을)?\s*(?:열렸|열었|열린|열었다)",
        reply,
    ):
        issues.append("door_open_overclaim")

    if re.search(
        r"(?:USB|AI-USB-17|저장장치)"
        r".{0,60}(?:연결됐|연결되었|연결 기록)",
        reply,
        re.IGNORECASE,
    ):
        issues.append("usb_connection_overclaim")

    if "ev_maintenance_note" not in discovered:

        if re.search(
            r"(?:22\s*:\s*40|"
            r"22\s*시\s*40\s*분|"
            r"(?:오후|밤)\s*10\s*시\s*40\s*분)",
            reply,
        ):
            issues.append("undiscovered_time")

    return issues


class OptimizedPersonaPromptBuilder(
    MemoryAwarePromptBuilder
):

    def build(self, invocation):

        messages = super().build(invocation)

        payload = json.loads(
            messages[0]["content"]
        )

        payload["persona_style_profile"] = STYLES.get(
            invocation.agent_id, {}
        )

        payload["rules"].extend([
            "질문의 핵심에 먼저 직접 답한다.",
            "질문과 관계없는 이전 알리바이를 반복하지 않는다.",
            "인물별 어미와 어휘를 자연스럽게 적용한다.",
            "말투 규칙이나 성격 설정 자체를 설명하지 않는다.",
            "카드 인증 성공을 실제 문 개방이나 사람의 출입으로 확대하지 않는다.",
            "USB 읽기 작업량을 연결 시각이나 실제 반출량으로 확대하지 않는다.",
            "자신의 기존 행동 진술과 시스템 기록을 구분한다.",
            "시스템 기록을 사건 현장의 직접 목격으로 표현하지 않는다.",
            "확인되지 않은 카메라 기록의 존재를 추측하지 않는다.",
            "새로운 알리바이나 시스템 오류를 만들어내지 않는다.",
            "발견되지 않은 증거의 내용과 시각을 공개하지 않는다.",
            "현재 공개 증거의 범위와 자신의 지식 범위를 지킨다.",
        ])

        messages[0]["content"] = json.dumps(
            payload,
            ensure_ascii=False,
        )

        return messages


class GroundedPersonaTransport:

    def __init__(self, base_transport):

        self.base = base_transport
        self.provider = base_transport.provider
        self.model = base_transport.model

        self.stats = Counter()
        self.last_trace = {}

    def public_status(self):

        return {
            **self.base.public_status(),
            "grounding_guard_enabled": True,
            "grounding_guard_statistics": dict(
                self.stats
            ),
        }

    def generate_suspect_reply(
        self, invocation, prompt, intent
    ):

        discovered = {
            item["id"]
            for item in invocation.public_evidence
        }

        self.last_trace = {
            "initial_flags": [],
            "retry_flags": [],
            "retry": False,
            "guard_fallback": False,
        }

        output = self.base.generate_suspect_reply(
            invocation,
            prompt,
            intent,
        )

        self.stats["initial_generations"] += 1

        issues = grounding_issues(
            output.reply,
            discovered,
        )

        self.last_trace["initial_flags"] = issues

        if not issues:

            self.stats["initial_pass"] += 1

            return output

        self.stats["retry_requests"] += 1
        self.last_trace["retry"] = True

        corrected = [
            dict(message)
            for message in prompt
        ]

        system = json.loads(
            corrected[0]["content"]
        )

        system["generation_correction"] = {
            "instruction": (
                "직전 생성에서 근거 범위를 벗어났다. "
                "공개된 사실만 사용하여 현재 질문에 다시 답한다."
            ),
            "error_categories": issues,
        }

        corrected[0]["content"] = json.dumps(
            system,
            ensure_ascii=False,
        )

        second = self.base.generate_suspect_reply(
            invocation,
            corrected,
            intent,
        )

        second_issues = grounding_issues(
            second.reply,
            discovered,
        )

        self.last_trace["retry_flags"] = second_issues

        if not second_issues:

            self.stats["retry_pass"] += 1

            usage = Counter(
                output.usage_metadata
            )

            usage.update(second.usage_metadata)

            return second.model_copy(
                update={
                    "latency_ms": (
                        (output.latency_ms or 0)
                        + (second.latency_ms or 0)
                    ),
                    "usage_metadata": dict(usage),
                }
            )

        self.stats["guard_fallback"] += 1
        self.last_trace["guard_fallback"] = True

        safe_replies = {
            "yoon-seojin": (
                "확인되지 않은 내용을 사실로 "
                "단정할 수는 없습니다."
            ),
            "park-minho": (
                "그건 제가 확인한 내용이 아닙니다."
            ),
            "choi-harin": (
                "그 부분은 직접 확인하지 못해서 "
                "확실하게 말씀드리기 어려워요."
            ),
        }

        return AgentTransportOutput(
            reply=safe_replies.get(
                invocation.agent_id,
                "확인하지 못한 사실입니다.",
            ),
            provider="rules",
            model="grounding-guard-v1",
            mode="rules",
            latency_ms=(
                (output.latency_ms or 0)
                + (second.latency_ms or 0)
            ),
        )
