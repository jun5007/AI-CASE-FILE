"""Reproduce and verify the exact V3 training datasets."""

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPRO = ROOT / "reproducibility"
SCRIPTS = REPRO / "verified_originals"

RAW_SHA256 = (
    "838ffb93edabff8497745fdbbd08615015e8e6e7f2c391cf2db8922e302e1581"
)

EXPECTED = {
    "processed/full_train.jsonl":
        "446dd3439402fcf9e2dc8629bc53e335a254dc3def78d92207e861a3792deb94",
    "processed/full_dev.jsonl":
        "b1d2d9c672039d776f21a6ce428bc45819e6ed8bc2f72fa8536a4810b22c03ee",
    "processed/fast_train.jsonl":
        "63c322d3008890ff12899b1683e1ce72592d9378c680d7d97b4b9bf7f0f24816",
    "processed/fast_dev.jsonl":
        "8d6f51f2dd72ed325019080f272595bb84328a7659f89b3489fa577f10064c54",
    "tokenized/train.jsonl":
        "eed2612806df211f250822fac8489715ec371993f02d7dda9b2cf792150be63d",
    "tokenized/dev.jsonl":
        "5b1d923a976cbe4297dfde3b516b920ff32769620a7465390905a12a3c731683",
}

MODEL = (
    ROOT / "models/base_metadata"
    / "Qwen3-8B-b968826d9c46dd6066d109eabc6255188de91218"
)


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)

    return h.hexdigest()


def run(script, *args):
    subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        check=True,
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--raw-zip", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--sampling-map", type=Path, required=True,
                        help="Locally authorized historical sampling map")
    parser.add_argument("--id-map", type=Path, required=True,
                        help="Locally authorized historical example ID map")

    args = parser.parse_args()

    raw_zip = args.raw_zip.resolve()
    output = args.output_dir.resolve()
    if output.is_relative_to(ROOT.parent):
        raise SystemExit("Output must be outside the repository.")
    for path, digest in [(args.sampling_map, "90f8bffcfe739fe009173a873099b4bb95fb1c5ac1cd03c11ed8494819d66061"),
                         (args.id_map, "5fedda53d0bd4e187b86457f84175b9f59b325acb4c7fb9b2c832a3ac916b18a")]:
        if sha256(path) != digest:
            raise SystemExit("Historical mapping hash mismatch")

    if output.exists() and any(output.iterdir()):
        raise SystemExit(
            "STOP: Use a new or empty output directory."
        )

    print("===== VERIFY RAW DATA =====", flush=True)

    if sha256(raw_zip) != RAW_SHA256:
        raise SystemExit("RAW ZIP SHA256 MISMATCH")

    print("RAW ZIP SHA256: PASS", flush=True)

    output.mkdir(parents=True, exist_ok=True)

    raw = output / "raw"
    raw.mkdir(exist_ok=True)

    print("\n===== EXTRACT RAW DATA =====", flush=True)

    with zipfile.ZipFile(raw_zip) as archive:

        for name in archive.namelist():

            target = (raw / name).resolve()

            if not target.is_relative_to(raw.resolve()):
                raise SystemExit("Unsafe archive path")

        archive.extractall(raw)

    candidates = [raw] + [
        p for p in raw.rglob("*") if p.is_dir()
    ]

    roots = [
        p for p in candidates
        if (p / "Training").is_dir()
        and (p / "Validation").is_dir()
    ]

    if len(roots) != 1:
        raise SystemExit(
            "Cannot uniquely identify AI Hub dataset root"
        )

    raw_root = roots[0]

    print("\n===== PREPROCESSING =====", flush=True)

    run(
        SCRIPTS / "rebuild_v3_preprocessing.py",
        "--raw-root", raw_root,
        "--sampling-map", args.sampling_map.resolve(),
        "--output-dir", output / "processed",
    )

    print("\n===== TOKENIZATION =====", flush=True)

    run(
        SCRIPTS / "rebuild_v3_tokenization.py",
        "--input-dir", output / "processed",
        "--model-dir", MODEL,
        "--output-dir", output / "tokenized",
        "--id-map", args.id_map.resolve(),
    )

    print("\n===== EXACT REPRODUCTION CHECK =====", flush=True)

    passed = 0

    for name, expected in EXPECTED.items():

        path = output / name
        actual = sha256(path)

        if actual == expected:
            print("PASS:", name)
            passed += 1
        else:
            print("FAIL:", name)
            print("Expected:", expected)
            print("Actual:  ", actual)

    print("\nSHA256 MATCH:", passed, "/ 6")

    if passed != 6:
        raise SystemExit(1)

    print("V3 EXACT DATA REPRODUCTION: PASS")


if __name__ == "__main__":
    main()
