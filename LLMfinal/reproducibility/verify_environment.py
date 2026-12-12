"""Read-only comparison against recorded environment; no model loads or GPU training."""
import argparse
import importlib.metadata as md
import json
import platform
import subprocess
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gpu", action="store_true", help="Also query NVIDIA driver/GPU via nvidia-smi")
    a = p.parse_args()
    ref = json.loads(Path(__file__).with_name("expected_environment.json").read_text(encoding="utf-8"))
    actual = platform.python_version()
    ok = actual == ref["python"]
    print(f"Python: {actual} / expected {ref['python']}")
    for name, expected in ref["packages"].items():
        try:
            value = md.version(name)
        except md.PackageNotFoundError:
            value = "missing"
        match = value == expected
        ok = ok and match
        print(f"{'PASS' if match else 'DIFFERENT'} {name}: {value} / {expected}")
    if a.gpu:
        try:
            result = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free", "--format=csv"], check=True, capture_output=True, text=True, timeout=10)
            print(result.stdout.strip())
            print("GPU listing only; not a CUDA/BF16 or memory-load test.")
        except (OSError, subprocess.SubprocessError):
            print("GPU query unavailable")
            ok = False
    print("Historical package comparison only; no end-to-end reproduction claim.")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
