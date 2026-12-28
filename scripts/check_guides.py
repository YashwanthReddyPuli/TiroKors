"""Offline checks for local documentation and navigation."""

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def main():
    docs = [ROOT / name for name in ("README.md", "WINDOWS.md", "CONTRIBUTING.md")]
    docs.extend(sorted((ROOT / "docs").rglob("*.md")))
    problems = []
    index = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    for doc in docs:
        name = doc.relative_to(ROOT)
        content = doc.read_text(encoding="utf-8")
        if doc.parent.name == "guides" and f"(guides/{doc.name})" not in index:
            problems.append(f"{name} missing from documentation index")
        if content.count("```") % 2:
            problems.append(f"{name} has an unclosed code fence")
        for link in re.findall(r"\]\(([^)]+)\)", content):
            target = urlsplit(link)
            if target.scheme or not target.path:
                continue
            path = (doc.parent / unquote(target.path)).resolve()
            if not path.is_relative_to(ROOT) or not path.exists():
                problems.append(f"{name} links to missing local path {link}")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"Verified local links and guide index across {len(docs)} files.")


if __name__ == "__main__":
    main()
