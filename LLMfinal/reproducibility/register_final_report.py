"""Register the two exact, student-ID-omitted final report files. No Git push."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "report"
MANIFEST = REPORT / "final_report_20261214_manifest.json"
INDEX = REPORT / "README.md"
PENDING = "**파일 등록 상태:** 학번을 제거한 최신 PDF·Word는 생성 완료, GitHub 바이너리 등록 대기 중. 정확한 파일의 SHA-256은 [등록 매니페스트](final_report_20261214_manifest.json)를 참고한다. 최신 Markdown은 이미 등록되어 있다."
COMPLETE = """- [최신 최종 결과보고서 PDF (10쪽)](AI_CASE_FILE_Report_20261214_Public_Final.pdf)
- [최신 최종 결과보고서 Word](AI_CASE_FILE_Report_20261214_Public_Final.docx)

학번을 제거한 편집본이다. [파일 SHA-256](final_report_20261214_manifest.json). 저장소 전체의 공개 권한 검토는 별개이다."""
def matches(path, item):
    return path.is_file() and path.stat().st_size == item["bytes"] and hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--downloads", type=Path, required=True)
    a = p.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    index = INDEX.read_text(encoding="utf-8")
    if PENDING not in index and COMPLETE not in index:
        p.error("Unexpected report index; no files changed.")
    items = manifest["files"]
    for item in items:
        source = a.downloads / item["name"]
        dest = REPORT / item["name"]
        if not matches(source, item):
            p.error(f"Missing or incorrect file: {source}")
        if dest.exists() and not matches(dest, item):
            p.error(f"Refusing to overwrite different file: {dest}")
    for item in items:
        dest = REPORT / item["name"]
        if not dest.exists():
            shutil.copyfile(a.downloads / item["name"], dest)
        if not matches(dest, item):
            raise RuntimeError(f"Copy verification failed: {dest.name}")
        print("PASS", dest.name)
    INDEX.write_text(index.replace(PENDING, COMPLETE), encoding="utf-8")
    manifest["registration_status"] = "Exact report bytes verified in the registration working tree; remote registration requires git commit and push."
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("FINAL_REPORT_FILES: PASS")
    print("No git commit or push performed. Original historical reports preserved.")

if __name__ == "__main__":
    main()
