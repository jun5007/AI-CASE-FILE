import json
import hashlib

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent

profile_path = (
    ROOT / "corpus_profile"
    / "corpus_persona_profile_v1.json"
)

expected_sha = (
    "29264599020563eea64b51e479bb27ac544"
    "b035fb8f47e3987eae9e416ac8829"
)

actual_sha = hashlib.sha256(
    profile_path.read_bytes()
).hexdigest()

assert actual_sha == expected_sha

profile = json.loads(
    profile_path.read_text(encoding="utf-8")
)

assert profile["source_valid_segments"] == 34963
assert profile["raw_transcript_included"] is False

personas = {
    "analytical": {
        "role": "researcher",
        "style": "formal_analytical",
    },
    "practical": {
        "role": "facility_worker",
        "style": "direct_concise",
    },
    "observant": {
        "role": "security_worker",
        "style": "careful_haeyo",
    },
}

scenario_domains = [
    "document_archive",
    "equipment_storage",
    "office_security",
    "maintenance_room",
    "inventory_management",
    "research_facility",
    "warehouse_inspection",
    "meeting_room",
    "server_room",
    "access_control",
    "delivery_management",
    "shared_workspace",
]

rows = []
counts = Counter()

for persona, settings in personas.items():

    quotas = profile[
        "persona_profiles"
    ][persona]["target_feature_counts"]

    index = 0

    for feature, quota in quotas.items():

        for number in range(quota):

            domain = scenario_domains[
                index % len(scenario_domains)
            ]

            rows.append({
                "plan_id": (
                    f"CORPUS-{persona}-{index + 1:04d}"
                ),
                "persona_id": persona,
                "role": settings["role"],
                "style": settings["style"],
                "target_feature": feature,
                "scenario_domain": domain,
                "source": "corpus_informed_synthetic",
                "source_doi": profile["doi"],
                "source_profile_sha256": actual_sha,
                "fictional_context": None,
                "required_facts": [],
                "forbidden_claims": [],
                "messages": [],
                "generation_status": "pending",
                "review_status": "pending",
                "training_eligible": False,
            })

            counts[persona] += 1
            index += 1

assert len(rows) == 540

assert all(
    counts[persona] == 180
    for persona in personas
)

assert len({
    row["plan_id"] for row in rows
}) == 540

output = (
    ROOT / "dataset"
    / "corpus_generation_plan_v1.jsonl"
)

with output.open("x", encoding="utf-8") as stream:

    for row in rows:

        stream.write(
            json.dumps(
                row,
                ensure_ascii=False
            ) + "\n"
        )

print("=== STEP 221-9-D-4-A ===")
print("Source profile integrity: PASS")
print("Corpus-informed plans:", len(rows))
print("Persona distribution:", dict(counts))
print("Scenario domains:", len(scenario_domains))
print("Source language features:", 13)
print("Generated dialogues: 0")
print("Training eligible examples: 0")
print("Plan file:", output)
print("Training performed: NO")
print("Servers restarted: NO")
print("=== STEP 221-9-D-4-A COMPLETE ===")
