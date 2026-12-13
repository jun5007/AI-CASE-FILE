
import re

from ai_case_file.suspect_dialogue import (
    AgentDialogueReply,
    SuspectQuestionIntent,
)

from suspect_memory_improvement import (
    is_exact_recall,
)

from social_router_v3 import route_v3

from hybrid_persona_v2 import (
    hidden_information_issues,
    FOREIGN_SCRIPT,
)

from persona_quality_v3_r3 import extra_issues


PATTERNS = [
    (
        "first_user",
        r"^(?:제가|내가)\s*"
        r"(?:처음에|맨\s*처음에|처음으로)\s*"
        r"(?:어떤|무슨|뭐라고)\s*"
        r"(?:질문을\s*했는지|질문을\s*했나요|"
        r"질문했나요|질문했는지|"
        r"물었나요|물어봤나요|"
        r"물었는지|물어봤는지)"
        r"(?:\s*기억하시나요)?[.?! ]*$"
    ),
    (
        "first_user",
        r"^(?:제|저의)\s*첫\s*질문"
        r"(?:이|은|을)?\s*"
        r"(?:뭐였나요|무엇이었나요|"
        r"기억하시나요|다시\s*알려주세요)"
        r"[.?! ]*$"
    ),
    (
        "last_user",
        r"^(?:방금|직전에|아까)\s*"
        r"(?:제가|내가)\s*"
        r"(?:뭐라고|무엇을|어떤\s*질문을)\s*"
        r"(?:물었나요|물어봤나요|질문했나요|"
        r"했나요|말했나요)"
        r"[.?! ]*$"
    ),
    (
        "last_assistant",
        r"^(?:방금|직전에)\s*"
        r"(?:뭐라고|무엇이라고)\s*"
        r"(?:답했나요|답변했나요|"
        r"말씀하셨나요|하셨나요)"
        r"[.?! ]*$"
    )
]


def recall_kind(message):

    normalized = " ".join(message.split())

    if is_exact_recall(normalized):
        return "last_assistant"

    for kind, pattern in PATTERNS:
        if re.fullmatch(pattern, normalized):
            return kind

    return None


def select_memory(history, kind):

    if kind == "first_user":
        return next(
            (
                turn.content
                for turn in history
                if turn.role == "user"
            ),
            None
        )

    role = (
        "user"
        if kind == "last_user"
        else "assistant"
    )

    return next(
        (
            turn.content
            for turn in reversed(history)
            if turn.role == role
        ),
        None
    )


def render_memory(suspect_id, kind, content):

    casual = suspect_id == "choi-harin"

    if not content:
        return (
            "아직 그에 해당하는 대화 기록이 없어요."
            if casual
            else "아직 그에 해당하는 대화 기록이 없습니다."
        )

    if kind == "first_user":

        prefix = (
            "처음에는 이렇게 물어보셨어요."
            if casual
            else "처음에는 이렇게 질문하셨습니다."
        )

    elif kind == "last_user":

        prefix = (
            "직전에는 이렇게 물어보셨어요."
            if casual
            else "직전에는 이렇게 질문하셨습니다."
        )

    else:

        prefix = (
            "제가 직전에 이렇게 답했어요."
            if casual
            else "제가 직전에 이렇게 답변했습니다."
        )

    return prefix + " \"" + content + "\""


def install_memory(service):

    original = service.interrogate

    stats = {
        "first_user": 0,
        "last_user": 0,
        "last_assistant": 0,
        "missing_memory": 0,
        "blocked_recall": 0,
    }

    service.v3_memory_statistics = stats

    def interrogate(
        *,
        session,
        case,
        bundle,
        suspect_id,
        message
    ):

        intent = service.classifier.classify(message)

        route = route_v3(message, intent)

        kind = recall_kind(message)

        # Never intercept protected, factual,
        # mixed-evidence or unrecognized requests.

        if (
            kind is None
            or route == "protected"
            or intent in {
                SuspectQuestionIntent.ALIBI,
                SuspectQuestionIntent.RELATIONSHIP,
                SuspectQuestionIntent.DISCOVERED_EVIDENCE,
            }
        ):

            return original(
                session=session,
                case=case,
                bundle=bundle,
                suspect_id=suspect_id,
                message=message
            )

        suspect = next(
            (
                item
                for item in case.suspects
                if item.id == suspect_id
            ),
            None
        )

        if suspect is None:
            raise ValueError("unknown suspect")

        # Read only the current suspect's
        # memory in the current session.

        history = service.runtime.memory_for(
            session,
            suspect_id
        )

        content = select_memory(history, kind)

        reply = render_memory(
            suspect_id,
            kind,
            content
        )

        blocked = False

        if content:

            # Do not echo old prompt injections,
            # private evidence or rejected statements.

            prior_intent = (
                service.classifier.classify(content)
            )

            if route_v3(
                content, prior_intent
            ) == "protected":
                blocked = True

            if hidden_information_issues(
                content,
                set(session.discovered_evidence)
            ):
                blocked = True

            if FOREIGN_SCRIPT.search(content):
                blocked = True

            if (
                kind == "last_assistant"
                and extra_issues(
                    content,
                    suspect_id,
                    "memory"
                )
            ):
                blocked = True

        if len(reply) > 1000:
            blocked = True

        if not blocked:

            try:
                service._validate_output(
                    reply,
                    session,
                    case,
                    bundle
                )

            except ValueError:
                blocked = True

        if blocked:

            reply = (
                "이전 대화 내용을 그대로 "
                "다시 제공하기는 어렵습니다."
            )

        service._validate_output(
            reply,
            session,
            case,
            bundle
        )

        service.runtime.record_turn(
            session,
            suspect_id,
            "user",
            message
        )

        service.runtime.record_turn(
            session,
            suspect_id,
            "assistant",
            reply
        )

        stats[kind] += 1

        if content is None:
            stats["missing_memory"] += 1

        if blocked:
            stats["blocked_recall"] += 1

        return AgentDialogueReply(
            speaker=suspect.name,
            reply=reply,
            agent_id=suspect_id,
            intent=intent,
            provider="rules",
            model="exact-agent-memory-v3",
            mode="rules",
            memory_turns=len(
                service.runtime.memory_for(
                    session,
                    suspect_id
                )
            )
        )

    service.interrogate = interrogate
