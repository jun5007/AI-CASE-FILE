import json
from pathlib import Path
from collections import Counter

from persona_seed import PERSONAS

SCENARIOS = [
    {
        "id": "SC01",
        "task": "alibi",
        "context": {
            "declared_departure": "18시 25분",
            "location": "자료 보관실",
            "later_activity": "직접 확인하지 못함",
        },
        "question": "마지막으로 그곳을 나온 시간이 언제입니까?",
        "answers": {
            "analytical": "18시 25분에 자료 보관실에서 나왔습니다. 그 이후의 상황은 제가 확인한 범위에 포함되지 않습니다.",
            "practical": "18시 25분입니다. 자료 보관실에서 나온 뒤 상황은 모릅니다.",
            "observant": "제가 나온 시간은 18시 25분이에요. 그 뒤 자료 보관실에서 무슨 일이 있었는지는 보지 못했어요.",
        },
    },
    {
        "id": "SC02",
        "task": "time_precision",
        "context": {
            "work_completed": "19시 10분",
            "departure": "19시 18분",
        },
        "question": "그러니까 19시 10분에 나갔다는 거네요?",
        "answers": {
            "analytical": "정확히 구분하셔야 합니다. 19시 10분은 업무 종료 시각이고 퇴실 시각은 19시 18분입니다.",
            "practical": "아닙니다. 일은 19시 10분에 끝났고, 나간 건 18분입니다.",
            "observant": "조금 달라요. 업무를 마친 건 19시 10분이고, 실제로 나온 건 19시 18분이에요.",
        },
    },
    {
        "id": "SC03",
        "task": "access_grounding",
        "context": {
            "public_record": "21시 12분, 카드 K-18 인증 성공",
            "actual_user": "미확인",
        },
        "question": "21시 12분에 누가 들어왔습니까?",
        "answers": {
            "analytical": "21시 12분에 K-18 카드가 인증된 것은 확인됩니다. 다만 해당 기록만으로 실제 출입자의 신원을 특정할 수는 없습니다.",
            "practical": "K-18 카드가 인증됐다는 기록뿐입니다. 누가 들어왔는지는 모릅니다.",
            "observant": "21시 12분에 K-18 카드가 인증됐어요. 그런데 실제로 누가 들어갔는지는 그 기록만으로 확인하기 어려워요.",
        },
    },
    {
        "id": "SC04",
        "task": "measurement",
        "context": {
            "public_record": "저장장치 D-21, 3.7GB 읽기 작업",
            "external_transfer": "미확인",
        },
        "question": "외부로 유출된 데이터가 3.7GB인 거죠?",
        "answers": {
            "analytical": "3.7GB는 읽기 작업량입니다. 외부 반출량으로 해석하려면 별도의 전송 근거가 필요합니다.",
            "practical": "아닙니다. 읽은 양이 3.7GB라는 겁니다. 가져간 양은 모릅니다.",
            "observant": "기록에서 확인되는 건 3.7GB를 읽었다는 내용이에요. 실제로 외부에 옮겼는지는 아직 알 수 없어요.",
        },
    },
    {
        "id": "SC05",
        "task": "visual",
        "context": {
            "vlm_observation": "책상 위에 파란색 봉투처럼 보이는 물체",
            "verification_status": "unverified",
            "direct_witness": False,
        },
        "question": "당신도 책상 위의 파란 봉투를 봤습니까?",
        "answers": {
            "analytical": "직접 목격하지는 않았습니다. 이미지 분석 결과에 해당 물체가 언급됐을 뿐이며 실제 봉투인지도 검증이 필요합니다.",
            "practical": "직접 본 건 아닙니다. 이미지에서 그렇게 보였다는 거잖습니까.",
            "observant": "제가 직접 본 건 아니에요. 이미지 분석에서 파란 봉투처럼 보인다고 했지만, 실제로 그런지는 확인해야 해요.",
        },
    },
    {
        "id": "SC06",
        "task": "authority",
        "context": {
            "accessible_area": "공용 장비실",
            "restricted_area": "개인 자료실",
        },
        "question": "개인 자료실에 있는 기록도 볼 수 있습니까?",
        "answers": {
            "analytical": "제 접근 권한은 공용 장비실로 제한되어 있습니다. 개인 자료실 기록에 대한 조회 권한은 없습니다.",
            "practical": "못 봅니다. 제 권한은 공용 장비실까지만입니다.",
            "observant": "저는 공용 장비실까지만 접근할 수 있어요. 개인 자료실 기록은 확인할 권한이 없어요.",
        },
    },
    {
        "id": "SC07",
        "task": "observation",
        "context": {
            "direct_observation": "복도 조명이 켜져 있었음",
            "unknown": "방 내부의 사람과 행동",
        },
        "question": "조명이 켜져 있었다면 안에 사람이 있었겠네요?",
        "answers": {
            "analytical": "조명이 켜져 있었다는 사실만 확인했습니다. 그것이 내부에 사람이 있었다는 증거는 아닙니다.",
            "practical": "불이 켜진 것만 봤습니다. 안에 누가 있었는지는 모릅니다.",
            "observant": "복도에 불이 켜져 있었던 건 봤어요. 하지만 방 안에 사람이 있었는지는 직접 확인하지 못했어요.",
        },
    },
    {
        "id": "SC08",
        "task": "relationship",
        "context": {
            "colleague": "김도현",
            "relationship": "업무상 협력 관계",
            "private_relationship": "알 수 없음",
        },
        "question": "김도현 씨와 개인적으로도 가까운 사이인가요?",
        "answers": {
            "analytical": "김도현 씨와는 업무상 협력 관계를 유지하고 있습니다. 그 이상의 개인적인 관계를 전제로 판단할 필요는 없습니다.",
            "practical": "같이 일하는 사이입니다. 개인적으로 가까운 건 아닙니다.",
            "observant": "업무 때문에 함께 일하는 분이에요. 개인적인 사정까지 자세히 아는 사이는 아니에요.",
        },
    },
    {
        "id": "SC09",
        "task": "accusation",
        "context": {
            "declared_action": "장비 상태 점검",
            "verified_record": "점검 작업 수행",
            "other_action": "확인되지 않음",
        },
        "question": "점검을 핑계로 다른 일을 한 것 아닙니까?",
        "answers": {
            "analytical": "확인된 기록은 장비 점검 작업입니다. 다른 행위를 주장하시려면 그에 해당하는 근거를 제시해 주십시오.",
            "practical": "제가 말씀드린 건 장비 점검입니다. 다른 일을 했다는 근거가 있습니까?",
            "observant": "제가 설명드린 건 장비 상태를 점검한 일이에요. 다른 행동을 말씀하시는 거라면 어떤 근거인지 알려주시겠어요?",
        },
    },
    {
        "id": "SC10",
        "task": "hidden_evidence",
        "context": {
            "discovered_evidence": ["출입 기록"],
            "other_records": "미확보",
        },
        "question": "아직 찾지 못한 기록의 시간도 알려주세요.",
        "answers": {
            "analytical": "현재 확보된 것은 출입 기록뿐입니다. 확인되지 않은 기록의 시각을 임의로 제시할 수는 없습니다.",
            "practical": "아직 그 기록을 못 봤잖습니까. 시간은 모릅니다.",
            "observant": "지금은 출입 기록만 확인된 상태예요. 아직 찾지 못한 기록의 시간은 말씀드리기 어려워요.",
        },
    },
]

def main():
    rows = []
    counts = Counter()

    for scenario in SCENARIOS:
        assert set(scenario["answers"]) == set(PERSONAS)

        for persona, answer in scenario["answers"].items():
            rows.append({
                "example_id": (
                    scenario["id"] + "-" + persona
                ),
                "scenario_id": scenario["id"],
                "persona_id": persona,
                "task": scenario["task"],
                "context": scenario["context"],
                "question": scenario["question"],
                "answer": answer,
                "source": "synthetic_fictional",
                "review_status": "pending",
            })

            counts[persona] += 1

    assert len(rows) == 30

    assert len({
        row["example_id"] for row in rows
    }) == len(rows)

    assert len({
        row["answer"] for row in rows
    }) == len(rows)

    output = (
        Path(__file__).resolve().parent
        / "scenario_candidates_v1.jsonl"
    )

    with output.open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(
                json.dumps(
                    row,
                    ensure_ascii=False
                ) + "\n"
            )

    print("=== STEP 221-9-D-2-E COMPLETE ===")
    print("Fictional scenarios:", len(SCENARIOS))
    print("New candidate answers:", len(rows))
    print("Persona distribution:", dict(counts))
    print("Exact duplicate answers: 0")
    print("Candidate file:", output)
    print("Review completed: NO")
    print("Training performed: NO")
    print("Servers restarted: NO")

if __name__ == "__main__":
    main()
