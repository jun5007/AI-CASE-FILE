"""Reconstructed AI Hub Persona 044 preprocessing pipeline."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

SYSTEM_BASE = (
    "\ub2f9\uc2e0\uc740 \uc8fc\uc5b4\uc9c4 "
    "\uc778\ubb3c \uc124\uc815\uc744 "
    "\uc77c\uad00\ub418\uac8c \uc720\uc9c0\ud558\uace0 "
    "\ud55c\uad6d\uc5b4\ub85c "
    "\uc790\uc5f0\uc2a4\ub7fd\uac8c "
    "\ub300\ud654\ud569\ub2c8\ub2e4."
)

ALLOWED = {
    "\uc131\uaca9/\uac00\uce58\uad00",
    "\uc9c1\uc5c5\uad70",
    "\ucde8\ubbf8/\uad00\uc2ec\uc0ac",
}

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8", newline="\r\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(path.name, "records:", len(rows))
    print("SHA256:", sha256(path))


def rebuild_full(root, raw_split):

    folder = next(
        p for p in (root / raw_split).iterdir()
        if p.is_dir() and p.name.startswith("02.")
    )

    rows = []

    for archive in sorted(folder.glob("*.zip")):

        topic = archive.stem[3:].rstrip(";")

        with zipfile.ZipFile(archive) as z:

            for name in z.namelist():

                if not name.lower().endswith(".json"):
                    continue

                obj = json.loads(
                    z.read(name).decode("utf-8-sig")
                )

                info = obj["info"]
                rating = info["evaluation"]["avg_rating"]

                if rating < 4.0:
                    continue

                group = hashlib.sha256(
                    info["id"].encode("utf-8")
                ).hexdigest()

                for person in info["personas"]:

                    target = str(person["persona_id"])

                    profiles = [
                        p["profile"]
                        for p in person["persona"]
                        if p["profile_major"] in ALLOWED
                    ]

                    if not profiles:
                        profiles = [
                            p["profile"]
                            for p in person["persona"]
                        ]

                    system = "\n".join(
                        [SYSTEM_BASE] + profiles
                    )

                    messages = [
                        {
                            "role": (
                                "assistant"
                                if str(u["persona_id"]) == target
                                else "user"
                            ),
                            "content": " ".join(u["text"].split())
                        }
                        for u in obj["utterances"]
                    ]

                    while messages and messages[0]["role"] != "user":
                        messages.pop(0)

                    while messages and messages[-1]["role"] != "assistant":
                        messages.pop()

                    rows.append({
                        "source": "AIHUB_PERSONA_044",
                        "group_id": group,
                        "target_persona": target,
                        "topic": topic,
                        "rating": rating,
                        "messages": [
                            {
                                "role": "system",
                                "content": system
                            }
                        ] + messages
                    })

    return rows


def rebuild_fast(full, mapping):

    lookup = {
        (r["group_id"], r["target_persona"]): r
        for r in full
    }

    rows = []

    for entry in mapping:

        original = lookup[
            (entry["group_id"], entry["target_persona"])
        ]

        start = entry["start"]
        size = entry["size"]

        row = dict(original)

        row["messages"] = (
            original["messages"][:1] +
            original["messages"][start:start+size]
        )

        assert len(row["messages"]) == size + 1

        rows.append(row)

    return rows


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--raw-root", type=Path, required=True)
    parser.add_argument("--sampling-map", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)

    args = parser.parse_args()

    mapping = json.loads(
        args.sampling_map.read_text(encoding="utf-8")
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)

    for split, raw_split in [
        ("train", "Training"),
        ("dev", "Validation")
    ]:

        print("\n===== REBUILD", split.upper(), "=====")

        full = rebuild_full(args.raw_root, raw_split)

        write_jsonl(
            args.output_dir / f"full_{split}.jsonl",
            full
        )

        fast = rebuild_fast(full, mapping[split])

        write_jsonl(
            args.output_dir / f"fast_{split}.jsonl",
            fast
        )


if __name__ == "__main__":
    main()
