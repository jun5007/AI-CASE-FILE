"""Read-only byte/hash and JSONL count verification; never prints dataset text."""
import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[1] / "datasets/manifests/expected_datasets.json"

def check(directory, files):
    all_ok = True
    for name, meta in files.items():
        p = directory / name
        try:
            if not p.is_file() or p.is_symlink():
                raise ValueError("missing or symbolic link")
            h = hashlib.sha256()
            count = 0
            with p.open("rb") as f:
                for line in f:
                    h.update(line)
                    if line.strip():
                        json.loads(line)
                        count += 1
            ok = h.hexdigest() == meta["sha256"] and count == meta["records"]
            if "bytes" in meta:
                ok = ok and p.stat().st_size == meta["bytes"]
            print(f"{'PASS' if ok else 'FAIL'} {name}: rows={count}, SHA256={h.hexdigest()}")
        except (OSError, ValueError, UnicodeError):
            ok = False
            print(f"FAIL {name}: missing/unreadable/invalid JSONL")
        all_ok = all_ok and ok
    return all_ok

def main():
    groups = json.loads(MANIFEST.read_text(encoding="utf-8"))["groups"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=groups)
    parser.add_argument("--directory", type=Path, help="Local authorized data directory; defaults to repository-relative path")
    args = parser.parse_args()
    group = groups[args.stage]
    # Historical manifest paths describe the school-server layout.
    # The submission stores reviewed/tokenized files under datasets/.
    local_groups = {
        "v1_initial_candidate", "v1_reviewed", "v1_tokenized",
        "v2_reviewed", "v2_tokenized", "v3_tokenized",
    }
    root = MANIFEST.parents[2]
    default = (root / "datasets" / args.stage
               if args.stage in local_groups
               else root / group["relative_directory"])
    directory = args.directory or default
    return 0 if check(directory, group["files"]) else 1

if __name__ == "__main__":
    raise SystemExit(main())
