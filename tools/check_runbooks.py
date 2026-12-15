"""Check that every runbook has the sections its type requires and contains nothing private.

Usage: python tools/check_runbooks.py [repo_root]
Exit code 0 when everything is fine, 1 when any problem is found.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED = {
    "incident": ["Symptoms", "Impact", "Diagnosis", "Root cause", "Fix", "Prevention"],
    "checklist": ["Before", "Cutover", "Rollback", "After"],
}

ALLOWED_HOSTS = {
    "github.com",
    "docs.aws.amazon.com",
    "aws.amazon.com",
    "169.254.169.254",
    "localhost",
    "example.com",
}

# (name, pattern). Placeholders such as ACCOUNT or REGION are fine, real values are not.
PRIVATE_PATTERNS = [
    ("12-digit number (AWS account id?)", re.compile(r"(?<![\d.])\d{12}(?![\d.])")),
    ("real ARN", re.compile(r"arn:aws[\w-]*:[\w-]+:[\w-]*:\d{12}:")),
    ("e-mail address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("IPv4 address", re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")
TYPE_LINE = re.compile(r"^\*\*Type:\*\*\s*(\w+)\s*$", re.MULTILINE)
HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


def check_file(path: Path) -> list[str]:
    """Return a list of problems found in one runbook (empty list = fine)."""
    text = path.read_text(encoding="utf-8")
    problems: list[str] = []

    if not re.match(r"# \S", text):
        problems.append("first line must be a '# Title' heading")

    kind = TYPE_LINE.search(text)
    if not kind or kind.group(1) not in REQUIRED:
        problems.append(f"needs a '**Type:** <{'|'.join(REQUIRED)}>' line")
    else:
        headings = HEADING.findall(text)
        for name in REQUIRED[kind.group(1)]:
            if name not in headings:
                problems.append(f"missing section '## {name}'")

    for name, pattern in PRIVATE_PATTERNS:
        if name == "IPv4 address":
            hits = [m for m in pattern.findall(text) if m not in ALLOWED_HOSTS]
        else:
            hits = pattern.findall(text)
        if hits:
            problems.append(f"contains a {name}: {hits[0]!r}")

    for host in URL.findall(text):
        if host not in ALLOWED_HOSTS and not host.endswith((".aws.amazon.com", ".github.com")):
            problems.append(f"link to a host that is not on the allow-list: {host}")
    return problems


def check_index(readme: Path, runbook_dir: Path) -> list[str]:
    """Every runbook file must be linked from the README index."""
    text = readme.read_text(encoding="utf-8")
    return [
        f"README.md does not link runbooks/{p.name}"
        for p in sorted(runbook_dir.glob("*.md"))
        if f"runbooks/{p.name}" not in text
    ]


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    files = sorted((root / "runbooks").glob("*.md"))
    if not files:
        print("no runbooks found")
        return 1
    failed = 0
    for path in files:
        for problem in check_file(path):
            failed += 1
            print(f"{path.relative_to(root)}: {problem}")
    for problem in check_index(root / "README.md", root / "runbooks"):
        failed += 1
        print(problem)
    print(f"{len(files)} runbooks checked, {failed} problem(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
