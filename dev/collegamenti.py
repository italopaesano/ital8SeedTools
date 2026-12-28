"""Checks that every link between the documents of this repository leads to a file that is there.

Usage: python dev/collegamenti.py      (it is part of `nix flake check`, among the documents)
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"\]\(([^)\s]+)\)")


def broken() -> list[str]:
    found = []
    for document in sorted(ROOT.rglob("*.md")):
        if {".git", ".claude", "node_modules"} & set(document.relative_to(ROOT).parts):
            continue
        for link in LINK.findall(re.sub(r"```.*?```", "", document.read_text("utf-8"), flags=re.DOTALL)):
            path = unquote(link.partition("#")[0])
            if path and "://" not in path and not path.startswith("mailto:") and not (document.parent / path).exists():
                found.append(f"{document.relative_to(ROOT)}: {link}")
    return found


if __name__ == "__main__":
    problems = broken()
    print("\n".join(problems) or "collegamenti: tutti a posto")
    sys.exit(bool(problems))
