"""Fail when blocked publication language appears in the staged tree."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable, List, Tuple


BLOCKED = (
    "a" + "pply",
    "a" + "pplied",
    "appli" + "cation",
    "appli" + "cations",
    "".join(chr(codepoint) for codepoint in (0x0627, 0x067E, 0x0644, 0x0627, 0x06CC)),
)
IGNORED_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
    "htmlcov",
    "logs",
    "target",
    "dbt_packages",
}


def iter_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in IGNORED_PARTS or part.endswith(".egg-info") for part in path.parts):
            continue
        yield path


def scan(root: Path) -> List[Tuple[str, str]]:
    findings: List[Tuple[str, str]] = []
    for path in iter_files(root):
        relative = path.relative_to(root).as_posix()
        relative_folded = relative.casefold()
        for term in BLOCKED:
            if term.casefold() in relative_folded:
                findings.append((relative, "path"))
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        folded = text.casefold()
        for term in BLOCKED:
            if term.casefold() in folded:
                findings.append((relative, "content"))
    return findings


def main(argv: List[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else ".").resolve()
    findings = scan(root)
    if findings:
        for path, location in findings:
            print("blocked term found in {0}: {1}".format(location, path), file=sys.stderr)
        return 1
    print("content guard passed for {0}".format(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
