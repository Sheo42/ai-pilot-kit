#!/usr/bin/env python3
"""A code pull request carries its code review file.

Every code PR keeps the full text of its automated code review in
`docs/reviews/YYYY-MM-DD-<topic>-code-review.md` (`docs/process.md`, "Reviews,
by tier"). This check fails a pull request that changes code and adds or
changes no such file, so a missing review is seen before the owner looks.

Code is any changed file outside `docs/` that is not a document (`DOC_SUFFIXES`,
`DOC_FILES`). A pull request from Dependabot (`GITHUB_HEAD_REF` starting with
`dependabot/`) is not checked: a bot's bump has no review thread.

Usage: python3 scripts/ci/reviews.py [repository root] [--base REF]
  --base REF   changed files from `git diff REF...HEAD` (default: origin/main;
               CI passes HEAD^1, the base side of the pull request's merge commit)
Exit 0 when the check passes or does not apply, 1 when the review file is missing.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from touched import changed_files  # noqa: E402 - after the path is set

DOC_SUFFIXES = (".md", ".txt")
DOC_FILES = ("KIT_VERSION", "LICENSE", ".gitignore")
REVIEW_RE = re.compile(r"docs/reviews/\d{4}-\d{2}-\d{2}-[^/]+-code-review\.md")


def code_files(files: list[str]) -> list[str]:
    """The changed files that are code, not documents."""
    return [
        f
        for f in files
        if not f.startswith("docs/") and not f.endswith(DOC_SUFFIXES) and Path(f).name not in DOC_FILES
    ]


def missing_review(files: list[str]) -> str | None:
    """Why the pull request fails, or None when it passes."""
    code = code_files(files)
    if not code or any(REVIEW_RE.fullmatch(f) for f in files):
        return None
    shown = ", ".join(code[:5]) + (f" and {len(code) - 5} more" if len(code) > 5 else "")
    return (
        f"This pull request changes code ({shown}) but adds no code review file "
        "docs/reviews/YYYY-MM-DD-<topic>-code-review.md (docs/process.md, \"Reviews, by tier\")."
    )


def main(argv: list[str]) -> int:
    args = list(argv)
    base = "origin/main"
    if "--base" in args:
        index = args.index("--base")
        if index + 1 >= len(args):
            print("--base needs a value", file=sys.stderr)
            return 2
        base = args[index + 1]
        del args[index : index + 2]
    if len(args) > 1:
        print(__doc__.split("Usage:")[1].split("Exit")[0].rstrip(), file=sys.stderr)
        return 2
    if os.environ.get("GITHUB_HEAD_REF", "").startswith("dependabot/"):
        print("Dependabot pull request: no code review file needed.")
        return 0
    try:
        files = changed_files(Path(args[0]) if args else Path("."), base)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    reason = missing_review(files)
    if reason:
        print(reason, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
