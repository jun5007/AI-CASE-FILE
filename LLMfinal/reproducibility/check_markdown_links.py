#!/usr/bin/env python3
"""Check local Markdown links in the repository without network access."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__"}


def destination(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<") and ">" in value:
        value = value[1:value.index(">")]
    else:
        value = value.split(maxsplit=1)[0] if value else ""
    return value.strip()


def main() -> int:
    broken: list[tuple[str, int, str]] = []
    scanned = 0

    for markdown in sorted(REPOSITORY_ROOT.rglob("*.md")):
        if any(part in SKIP_DIRS for part in markdown.parts):
            continue
        try:
            content = markdown.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            broken.append((str(markdown.relative_to(REPOSITORY_ROOT)), 0,
                           f"cannot read Markdown: {exc}"))
            continue

        scanned += 1
        for match in LINK_PATTERN.finditer(content):
            target = destination(match.group(1))
            if not target or target.startswith("#") or target.startswith("//"):
                continue

            parsed = urlsplit(target)
            if parsed.scheme or not parsed.path:
                continue

            relative_path = unquote(parsed.path)
            candidate = (REPOSITORY_ROOT / relative_path.lstrip("/")
                         if relative_path.startswith("/")
                         else markdown.parent / relative_path)
            if not candidate.exists():
                line = content.count("\n", 0, match.start()) + 1
                broken.append((str(markdown.relative_to(REPOSITORY_ROOT)),
                               line, target))

    if broken:
        print(f"MARKDOWN_LINK_CHECK: FAIL ({len(broken)} broken link(s), "
              f"{scanned} Markdown file(s) scanned)")
        for source, line, target in broken:
            print(f"FAIL {source}:{line}: {target}")
        return 1

    print(f"MARKDOWN_LINK_CHECK: PASS ({scanned} Markdown file(s) scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
