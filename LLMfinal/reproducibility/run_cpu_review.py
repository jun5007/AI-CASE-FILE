"""Prepare a fresh CPU-only checkout and test or serve the rule-based game."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[2]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--mode", choices=("test", "demo", "both"), default="test")
    p.add_argument("--full", action="store_true", help="Run all source tests instead of end-to-end tests")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    if sys.version_info[:2] != (3, 12):
        p.error("Use Python 3.12, the recorded server Python minor version.")
    work = a.work_dir.resolve()
    if work.exists() or work.is_relative_to(ROOT):
        p.error("Choose a NEW directory outside this repository.")
    if not 1024 <= a.port <= 65535:
        p.error("Port must be 1024..65535.")
    work.mkdir(parents=True)
    checkout = work / "checkout"
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("AI_CASE_", "QWEN_", "GEMINI_", "OPENAI_", "GOOGLE_API_KEY"))}
    env.update(GIT_LFS_SKIP_SMUDGE="1", PYTHONDONTWRITEBYTECODE="1")
    revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    def run(args, cwd=None):
        subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)
    run(["git", "clone", "--no-local", "--no-tags", str(ROOT), checkout])
    run(["git", "checkout", "--detach", revision], checkout)
    source = checkout / "LLMfinal/source"
    if (source / ".env").exists():
        raise SystemExit("Unexpected .env in fresh checkout; review before running.")
    print("Commit:", revision, flush=True)
    venv.EnvBuilder(with_pip=True).create(work / "venv")
    python = work / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-m", "pip", "install", "-r", source / "requirements-dev.txt"])
    run([python, "-m", "pip", "check"])
    env["PYTHONPATH"] = os.pathsep.join([str(source), str(source / "src")])
    if a.mode in ("test", "both"):
        tests = "tests" if a.full else "tests/test_stage014a_end_to_end.py"
        run([python, "-m", "pytest", tests, "-q", "-ra", "-p", "no:cacheprovider",
             "--basetemp", work / "pytest-temp",
             "--junitxml", work / "cpu-tests.xml"], source)
        print("CPU_RULES_TEST: PASS (" + tests + ")", flush=True)
        print("This is not a real LLM/VLM or GPU test.", flush=True)
        if os.name == "nt":
            print("POSIX-only permission test is skipped; Windows ACL security is not verified.", flush=True)
    if a.mode in ("demo", "both"):
        env.update(AI_CASE_LLM_PROVIDER="rules", AI_CASE_MENTOR_PROVIDER="rules",
                   AI_CASE_FEEDBACK_PROVIDER="rules", AI_CASE_SUSPECT_PROVIDER="rules",
                   AI_CASE_DETECTIVE_PROVIDER="rules", AI_CASE_JUDGE_PROVIDER="disabled",
                   AI_CASE_VLM_PROVIDER="metadata", AI_CASE_SESSION_PERSISTENCE_ENABLED="0",
                   AI_CASE_RAG_ENABLED="0")
        print(f"Rule-based demo only: http://127.0.0.1:{a.port} (Ctrl+C to stop)", flush=True)
        run([python, "-m", "uvicorn", "ai_case_file.main:app", "--app-dir", "src",
             "--host", "127.0.0.1", "--port", str(a.port)], source)

if __name__ == "__main__":
    main()
