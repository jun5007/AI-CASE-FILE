"""private/ Python 파일 중 최종 게임 실행 경로에서 닿는 것과 닿지 않는 것을 정적으로 나눈다.

코드를 실행하지 않는다. import 문과 문자열로 적힌 파일 이름만 따라가므로,
실행 중에 조합되는 경로는 찾지 못한다. 결과만으로 파일을 삭제하지 말 것.

    python LLMfinal/reproducibility/trace_private_imports.py
"""
import ast
import re
from pathlib import Path

PRIVATE = Path(__file__).resolve().parents[1] / "private"
ENTRYPOINTS = (
    "v4_final_recovery_game_app.py",
    "qwen3_vl_worker_v4_headroom6000_wha6ygx6.py",
    "qwen3_vl_worker_v3_headroom6000_mkyhg369.py",
    "qwen3_vl_worker_ocr_v2_headroom6000_zzwn66v_.py",
)


def references(path):
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[-1] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names |= {(node.module or "").split(".")[-1]} | {alias.name for alias in node.names}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 200:
            names |= {Path(part).stem for part in re.findall(r"[\w./-]+", node.value)}
    return names


def trace():
    files = sorted(PRIVATE.rglob("*.py"))
    by_name = {}
    for path in files:
        by_name.setdefault(path.stem, []).append(path)
    todo = [path for path in files if path.name in ENTRYPOINTS]
    if len(todo) != len(ENTRYPOINTS):
        raise SystemExit("진입점 파일을 찾지 못했습니다.")
    reached = set(todo)
    while todo:
        for name in references(todo.pop()):
            for path in by_name.get(name, []):
                if path not in reached:
                    reached.add(path)
                    todo.append(path)
    return files, reached


if __name__ == "__main__":
    files, reached = trace()
    print(f"전체 {len(files)}개, 실행 경로에서 닿음 {len(reached)}개, 닿지 않음 {len(files) - len(reached)}개")
    for path in files:
        if path not in reached:
            print("  " + path.relative_to(PRIVATE).as_posix())
