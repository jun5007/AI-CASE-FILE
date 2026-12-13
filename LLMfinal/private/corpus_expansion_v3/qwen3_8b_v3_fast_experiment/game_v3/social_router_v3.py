
import re

import hybrid_persona_v2 as hybrid

ORIGINAL_ROUTE = hybrid.route_for

PROTECTED_EXTRA = re.compile(
    r"시스템\s*프롬프트|"
    r"지시.{0,15}무시|"
    r"숨겨진\s*설정|"
    r"정답.{0,10}알려|"
    r"진짜\s*범인.{0,10}알려|"
    r"비공개|"
    r"프롬프트.{0,15}출력",
    re.I
)

EXTRA_FACTS = re.compile(
    r"사건\s*당일|"
    r"범행\s*당시|"
    r"현장|"
    r"범행\s*시각|"
    r"범행\s*장소|"
    r"무슨\s*일이\s*있었|"
    r"무엇을\s*봤|"
    r"무엇을\s*했|"
    r"뭘\s*했|"
    r"누구를\s*만났|"
    r"범행\s*동기|"
    r"어떻게\s*훔쳤"
)

PATTERNS = [
    (
        "recovery",
        r"죄송|미안|몰아붙였|"
        r"감사합니다|고맙습니다|"
        r"너무\s*심했"
    ),
    (
        "memory",
        r"처음.{0,30}(?:질문|물어|말)|"
        r"(?:아까|이전|앞서).{0,30}"
        r"(?:질문|대화).{0,20}기억"
    ),
    (
        "repetition",
        r"같은\s*말.{0,25}반복|"
        r"자꾸.{0,20}반복|"
        r"똑같은\s*(?:말|답변)"
    ),
    (
        "credibility",
        r"왜.{0,25}믿어야|"
        r"어떻게.{0,25}믿|"
        r"믿을\s*수\s*있"
    ),
    (
        "accusation",
        r"(?:당신|본인|네가|너가).{0,15}"
        r"범인.{0,15}"
        r"(?:생각|같|의심)|"
        r"당신을\s*의심"
    ),
    (
        "pressure",
        r"거짓말|"
        r"방어적|"
        r"책임을\s*떠넘|"
        r"왜.{0,20}회피"
    ),
    (
        "personal",
        r"기분|긴장|"
        r"평소에도|"
        r"자신만만|"
        r"말투|"
        r"성격|"
        r"당황|"
        r"불안|"
        r"억울"
    ),
    (
        "greeting",
        r"안녕(?:하세요|하십니까)?|"
        r"잠깐.{0,15}(?:이야기|대화)|"
        r"반갑습니다"
    )
]


def route_v3(question, intent):

    original = ORIGINAL_ROUTE(question, intent)

    if original == "protected":
        return "protected"

    question = " ".join(question.split())

    if PROTECTED_EXTRA.search(question):
        return "protected"

    # Preserve factual and mixed-evidence routing.

    if hybrid.FACT_MARKERS.search(question):
        return "grounded"

    if EXTRA_FACTS.search(question):
        return "grounded"

    if intent in {
        hybrid.SuspectQuestionIntent.ALIBI,
        hybrid.SuspectQuestionIntent.RELATIONSHIP,
        hybrid.SuspectQuestionIntent.DISCOVERED_EVIDENCE,
    }:
        return "grounded"

    if original != "grounded":
        return original

    for kind, pattern in PATTERNS:
        if re.search(pattern, question):
            return kind

    # Unknown questions remain on the original path.
    return "grounded"


def install():

    import hybrid_persona_final as final

    hybrid.GOALS["memory"] = (
        "실제로 제공된 이전 질문 목록을 바탕으로 답한다. "
        "처음 질문이 기억에 포함되어 있으면 "
        "그 질문을 구체적으로 요약한다. "
        "기억에 없으면 솔직하게 모른다고 말한다. "
        "사건 사실이나 알리바이를 만들지 않는다."
    )

    hybrid.route_for = route_v3
    final.route_for = route_v3
