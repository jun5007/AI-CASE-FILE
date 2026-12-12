from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
_ENVIRONMENT_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class DotenvLoadResult:
    exists: bool
    loaded_names: tuple[str, ...] = ()
    skipped_existing_names: tuple[str, ...] = ()
    invalid_line_numbers: tuple[int, ...] = ()

    def public_status(self) -> dict[str, int | bool]:
        """Return non-secret diagnostics only; values and paths are excluded."""

        return {
            "exists": self.exists,
            "loaded_count": len(self.loaded_names),
            "skipped_existing_count": len(self.skipped_existing_names),
            "invalid_line_count": len(self.invalid_line_numbers),
        }


def load_project_environment() -> DotenvLoadResult:
    return load_dotenv_file(PROJECT_ROOT / ".env")


def load_dotenv_file(path: Path, *, override: bool = False) -> DotenvLoadResult:
    """Load a small, explicit .env subset without logging secret values.

    Existing process variables win by default. Variable expansion and command
    substitution are deliberately unsupported.
    """

    if not path.is_file():
        return DotenvLoadResult(exists=False)
    loaded: list[str] = []
    skipped: list[str] = []
    invalid: list[int] = []
    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            invalid.append(line_number)
            continue
        name, raw_value = line.split("=", 1)
        name = name.strip()
        if not _ENVIRONMENT_NAME.fullmatch(name):
            invalid.append(line_number)
            continue
        value = _parse_value(raw_value.strip())
        if name in os.environ and not override:
            skipped.append(name)
            continue
        os.environ[name] = value
        loaded.append(name)
    return DotenvLoadResult(
        exists=True,
        loaded_names=tuple(loaded),
        skipped_existing_names=tuple(skipped),
        invalid_line_numbers=tuple(invalid),
    )


def _parse_value(raw_value: str) -> str:
    if len(raw_value) >= 2 and raw_value[0] == raw_value[-1] and raw_value[0] in {
        "'",
        '"',
    }:
        return raw_value[1:-1]
    # Only unquoted whitespace followed by # starts a comment. Secret values
    # containing # without preceding whitespace remain intact.
    return re.split(r"\s+#", raw_value, maxsplit=1)[0].strip()
