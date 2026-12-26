"""Read-only submission inspection: no GPU, network, training or dataset text output."""
import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/verified_originals"

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def verify_file(path, expected):
    if not path.is_file():
        return False
    return (path.stat().st_size == expected.get("bytes", path.stat().st_size)
            and digest(path) == expected["sha256"])

def committed(path):
    return subprocess.check_output(
        ["git", "-C", str(ROOT.parent), "show", "HEAD:LLMfinal/" + path])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-only", action="store_true",
                        help="Check committed LFS pointer metadata, not weight bytes")
    parser.add_argument("--v3-tokenized", type=Path,
                        help="Authorized local historical tokenized data (not included)")
    parser.add_argument("--sampling-map", type=Path)
    parser.add_argument("--id-map", type=Path)
    args = parser.parse_args()
    failed = []

    def check(label, condition):
        print(("PASS " if condition else "FAIL ") + label)
        if not condition:
            failed.append(label)

    print("=== Required submission files ===")
    required = [
        "README.md", "GETTING_STARTED.md",
        "docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx",
        "presentation/AI_CASE_FILE_최종.pptx", "presentation/README.md",
        "training/TRAINING_REPRODUCTION.md",
        "training/v1/train_qwen3_8b_persona.py",
        "training/v2/train_qwen3_8b_persona_v2_r1.py",
        "training/v3/train_v3_fast.py",
        "source/src/ai_case_file/main.py",
        "source/cases/private/ai-lab-secret.logical-validation.json",
        "source/artifacts/stage013b_gemini_results.json",
        "private/corpus_expansion_v3/qwen3_8b_v3_fast_experiment/game_v3/v4_final_recovery_game_app.py",
        "reproducibility/prepare_runtime.py", "reproducibility/setup_linux_runtime.sh",
        "reproducibility/launch_final_game.sh", "reproducibility/reproduce_v3_dataset.py",
        "reproducibility/check_markdown_links.py",
        "reproducibility/validate_resident_vlm_gpu.py",
        "reproducibility/verified_originals/rebuild_v3_preprocessing.py",
        "reproducibility/verified_originals/rebuild_v3_tokenization.py",
    ]
    for name in required:
        check(name, (ROOT / name).is_file())
    for name in required:
        if name.endswith(".py"):
            try:
                ast.parse((ROOT / name).read_text(encoding="utf-8-sig"))
                check("Python syntax: " + name, True)
            except (OSError, SyntaxError, UnicodeError):
                check("Python syntax: " + name, False)

    print("=== Dataset bytes and row counts ===")
    groups = load(ROOT / "datasets/manifests/expected_datasets.json")["groups"]
    stages = ["v1_reviewed", "v2_reviewed", "v1_tokenized", "v2_tokenized"]
    if args.v3_tokenized:
        stages.append("v3_tokenized")
    else:
        print("SKIP V3: authorized data access must be established separately")
    for stage in stages:
        for name, meta in groups[stage]["files"].items():
            path = (args.v3_tokenized / name if stage == "v3_tokenized"
                    else ROOT / "datasets" / stage / name)
            try:
                with path.open("rb") as stream:
                    count = sum(1 for line in stream if line.strip() and json.loads(line) is not None)
                ok = verify_file(path, meta) and count == meta["records"]
            except (OSError, ValueError):
                ok = False
            check(stage + "/" + name, ok)
    if args.sampling_map or args.id_map:
        if not (args.sampling_map and args.id_map):
            parser.error("Supply both maps or neither.")
        for name, expected in {
            "fast_sampling_map.json": "90f8bffcfe739fe009173a873099b4bb95fb1c5ac1cd03c11ed8494819d66061",
            "original_example_ids.json": "5fedda53d0bd4e187b86457f84175b9f59b325acb4c7fb9b2c832a3ac916b18a",
        }.items():
            path = args.sampling_map if name == "fast_sampling_map.json" else args.id_map
            check(name, path.is_file() and digest(path) == expected)

    print("=== Trained model files ===")
    for meta in load(ROOT / "models/trained_model_manifest.json"):
        name = meta["path"]
        path = ROOT / name
        if args.metadata_only and name.endswith((".safetensors", ".gguf")):
            pointer = committed(name).decode("ascii")
            ok = ("oid sha256:" + meta["sha256"] in pointer
                  and "size " + str(meta["bytes"]) in pointer)
            check("LFS pointer: " + name, ok)
        else:
            check("Weight/config bytes: " + name, verify_file(path, meta))

    print("=== Archived experiment evidence ===")
    for meta in load(EVIDENCE / "manifest.json"):
        check(meta["path"], verify_file(ROOT / meta["path"], meta))
    for meta in load(ROOT / "reproducibility/final_private_source_manifest.json")["files"]:
        path = meta["path"].removeprefix("LLMfinal/")
        data = committed(path)
        check("Committed runtime: " + path, len(data) == meta["bytes"]
              and hashlib.sha256(data).hexdigest() == meta["sha256"])

    suite = ET.parse(EVIDENCE / "final_runtime/pytest_results_retry.xml").getroot()
    suites = [suite] if suite.tag == "testsuite" else suite.findall("testsuite")
    tests = sum(int(s.get("tests", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) + int(s.get("failures", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    check("Recorded pytest: 434 tests, zero failures/errors/skips",
          tests == 434 and errors == 0 and skipped == 0)

    print("=== Recompute saved RAG results (not new inference) ===")
    rows = load(EVIDENCE / "rag/evaluation_result.json")["results"]
    positives = [r for r in rows if r["expected"]]
    check("20 queries: 16 relevant, 4 irrelevant", len(rows) == 20 and len(positives) == 16)
    expected_metrics = {
        "sparse": (0.625, 0.6145833333333333),
        "dense": (0.6875, 0.6041666666666666),
        "hybrid": (0.8125, 0.7291666666666666),
        "adaptive": (0.84375, 0.8229166666666666),
    }
    for method, (want_recall, want_mrr) in expected_metrics.items():
        recalls, reciprocal = [], []
        for row in positives:
            relevant = set(row["expected"])
            ranks = row["rankings"][method][:3]
            recalls.append(len(relevant.intersection(ranks)) / len(relevant))
            reciprocal.append(next((1 / i for i, fact in enumerate(ranks, 1)
                                    if fact in relevant), 0))
        recall = sum(recalls) / len(recalls)
        mrr = sum(reciprocal) / len(reciprocal)
        check(f"{method}: Recall@3={recall:.5f}, MRR@3={mrr:.5f}",
              abs(recall - want_recall) < 1e-9 and abs(mrr - want_mrr) < 1e-9)

    print("=== Markdown internal links ===")
    link_result = subprocess.run(
        [sys.executable, str(ROOT / "reproducibility/check_markdown_links.py")],
        cwd=ROOT.parent, capture_output=True, text=True, check=False)
    if link_result.stdout:
        print(link_result.stdout, end="")
    if link_result.stderr:
        print(link_result.stderr, file=sys.stderr, end="")
    check("Repository Markdown internal links", link_result.returncode == 0)

    print("=== Presentation and report structure ===")
    presentation = ROOT / "presentation" / "AI_CASE_FILE_최종.pptx"
    try:
        with zipfile.ZipFile(presentation) as archive:
            names = archive.namelist()
            slides = [n for n in names
                      if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
            video_exts = (".mp4", ".mov", ".avi", ".wmv", ".m4v")
            media_files = [n for n in names if n.lower().endswith(video_exts)]
            video_relationships = [
                n for n in names if n.endswith(".rels")
                and any(ext.encode("ascii") in archive.read(n).lower()
                        for ext in video_exts)
            ]
            ppt_ok = (archive.testzip() is None and len(slides) == 48
                      and not media_files and not video_relationships)
        check("AI_CASE_FILE_최종.pptx: 48 slides, no embedded video", ppt_ok)
    except (OSError, zipfile.BadZipFile):
        check("AI_CASE_FILE_최종.pptx: readable PPTX", False)

    report = ROOT / "docs/report/AI_CASE_FILE_Report_20261215_Public_Final.docx"
    try:
        with zipfile.ZipFile(report) as archive:
            report_ok = (archive.testzip() is None
                         and "word/document.xml" in archive.namelist())
        check("2026-12-15 final DOCX structure", report_ok)
    except (OSError, zipfile.BadZipFile):
        check("2026-12-15 final DOCX structure", False)

    print("Scope: file integrity, syntax and archived metrics only.")
    print("No new game execution, GPU training, semantic evaluation or media playback.")
    print("No data redistribution permission is established by this check.")
    print("SUBMISSION_FILE_CHECK: " + ("FAIL" if failed else "PASS"))
    return int(bool(failed))

if __name__ == "__main__":
    sys.exit(main())
