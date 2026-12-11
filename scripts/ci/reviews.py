#!/usr/bin/env python3
"""A code pull request carries its code review file.

Every code PR keeps the full text of its automated code review in
`docs/reviews/YYYY-MM-DD-<topic>-code-review.md` (`docs/process.md`, "Reviews,
by tier"). This check fails a pull request that changes code and adds or
changes no such file (a deleted or empty one does not count), so a missing
review is seen before the owner looks.

Code is any changed file outside the document folders (`DOC_DIRS`) that is not
a document (`DOC_SUFFIXES`, `DOC_FILES`); a project adjusts these lists to its
own repository. A pull request whose author is Dependabot (`PR_AUTHOR`, set by
the workflow from the pull request) is not checked: a bot's bump has no review
thread.

Usage: python3 scripts/ci/reviews.py [repository root] [--base REF] [--reviews DIR]
  --base REF     changed files from `git diff REF...HEAD` (default: origin/main;
                 CI passes HEAD^1, the base side of the pull request's merge commit)
  --reviews DIR  where the review files are (default: docs/reviews)
Exit 0 when the check passes or does not apply, 1 when the review file is missing.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

DOC_DIRS = ("docs/", "kit/docs/")
DOC_SUFFIXES = (".md", ".txt")
DOC_FILES = ("KIT_VERSION", "LICENSE", ".gitignore")
BOTS = ("dependabot[bot]",)


def changed(root: Path, base: str, kinds: str = "") -> list[str]:
    """Files changed since the branch left `base`; `kinds` filters them (`AM`: added or modified)."""
    command = ["git", "-C", str(root), "diff", "--name-only", "--no-renames", f"{base}...HEAD"]
    if kinds:
        command.insert(-1, f"--diff-filter={kinds}")
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603 - fixed arguments
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git diff {base}...HEAD failed")
    return [line for line in result.stdout.splitlines() if line]


def code_files(files: list[str]) -> list[str]:
    """The changed files that are code, not documents."""
    return [
        f
        for f in files
        if not f.startswith(DOC_DIRS) and not f.endswith(DOC_SUFFIXES) and Path(f).name not in DOC_FILES
    ]


def review_pattern(reviews: str) -> re.Pattern[str]:
    return re.compile(re.escape(reviews.rstrip("/")) + r"/\d{4}-\d{2}-\d{2}-[^/]+-code-review\.md")


def missing_review(
    files: list[str], written: list[str], root: Path = Path("."), reviews: str = "docs/reviews"
) -> str | None:
    """Why the pull request fails, or None when it passes. `written`: files added or modified."""
    code = code_files(files)
    pattern = review_pattern(reviews)
    found = [f for f in written if pattern.fullmatch(f) and (root / f).is_file() and (root / f).stat().st_size]
    if not code or found:
        return None
    shown = ", ".join(code[:5]) + (f" and {len(code) - 5} more" if len(code) > 5 else "")
    return (
        f"This pull request changes code ({shown}) but adds or changes no code review file "
        f"{reviews}/YYYY-MM-DD-<topic>-code-review.md that is not empty "
        '(docs/process.md, "Reviews, by tier").'
    )


def main(argv: list[str]) -> int:
    args = list(argv)
    options = {"--base": "origin/main", "--reviews": "docs/reviews"}
    for flag in options:
        if flag in args:
            index = args.index(flag)
            if index + 1 >= len(args):
                print(f"{flag} needs a value", file=sys.stderr)
                return 2
            options[flag] = args[index + 1]
            del args[index : index + 2]
    if len(args) > 1:
        print(__doc__.split("Usage:")[1].split("Exit")[0].rstrip(), file=sys.stderr)
        return 2
    if os.environ.get("PR_AUTHOR", "") in BOTS:
        print("Pull request from a bot: no code review file needed.")
        return 0
    root = Path(args[0]) if args else Path(".")
    try:
        files = changed(root, options["--base"])
        written = changed(root, options["--base"], "AM")
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    reason = missing_review(files, written, root, options["--reviews"])
    if reason:
        print(reason, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
