"""Read-only release screening. Reports paths and categories, not matching values."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--student-id", help="Locally supplied identifier to screen for")
    a = p.parse_args()
    tracked = git("ls-files", "-z").decode("utf-8").split("\0")
    findings = []
    patterns = {
        "school/storage path": rb"(?i)(?:/data/[0-9]{8}/|/home/[0-9]{8}/|[A-Z]:\\Users\\[^\\\s]+)",
        "private key marker": rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "known token format": rb"(?i)\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}|AIza[A-Za-z0-9_-]{35})\b",
    }
    if a.student_id:
        patterns["student identifier"] = re.escape(a.student_id.encode("utf-8"))
    for name in filter(None, tracked):
        path = ROOT / name
        low = name.casefold()
        reasons = []
        if any(x in low for x in ("/datasets/v3_tokenized/", "/fast_sampling_map.json", "/original_example_ids.json")):
            reasons.append("AI Hub-derived input")
        if path.suffix.casefold() in {".pptx", ".docx", ".pdf", ".zip", ".png", ".jpg", ".jpeg", ".mp4"}:
            reasons.append("binary asset: manual privacy/rights review")
        elif path.is_file():
            with path.open("rb") as stream:
                data = stream.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024 or b"\x00" in data:
                reasons.append("large/binary: manual review")
            else:
                for label, pattern in patterns.items():
                    if re.search(pattern, data):
                        reasons.append(label)
        if reasons:
            findings.append((name, reasons))
    for name, reasons in findings:
        print(name + " : " + "; ".join(reasons))
    history = git("log", "--all", "--full-history", "--format=%h", "--",
                  "LLMfinal/datasets/v3_tokenized",
                  "LLMfinal/reproducibility/fast_sampling_map.json",
                  "LLMfinal/reproducibility/original_example_ids.json")
    print("Current tracked-file review candidates:", len(findings))
    print("Past AI Hub paths present in reachable history:", bool(history.strip()))
    print("This screening does not certify all history, embedded media, secrets or licenses.")
    print("Keep the original repository private; publish only a separately reviewed clean snapshot.")
    return int(bool(findings or history.strip()))

if __name__ == "__main__":
    sys.exit(main())
