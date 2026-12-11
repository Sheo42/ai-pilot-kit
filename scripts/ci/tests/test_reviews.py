"""Tests of scripts/ci/reviews.py: a code pull request carries its code review file."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import reviews

REVIEW = "docs/reviews/2026-12-11-sign-in-code-review.md"


@pytest.mark.parametrize(
    ("files", "fails"),
    [
        (["src/app.py"], True),
        (["src/app.py", REVIEW], False),
        (["docs/process.md", "README.md", "KIT_VERSION", "kit/docs/todo/x.md"], False),
        ([".github/workflows/docs.yml"], True),
        (["src/app.py", "docs/reviews/2026-12-11-sign-in-challenge.md"], True),
        ([], False),
    ],
)
def test_missing_review(tmp_path: Path, files: list[str], fails: bool) -> None:
    for name in files:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x\n", encoding="utf-8")
    assert (reviews.missing_review(files, files, tmp_path) is not None) == fails


def test_an_empty_review_file_does_not_count(tmp_path: Path) -> None:
    (tmp_path / "docs/reviews").mkdir(parents=True)
    (tmp_path / REVIEW).write_text("", encoding="utf-8")
    assert reviews.missing_review(["src/app.py", REVIEW], [REVIEW], tmp_path) is not None


def test_the_message_names_the_code_and_the_file() -> None:
    reason = reviews.missing_review([f"src/m{i}.py" for i in range(7)], []) or ""
    assert "src/m0.py" in reason and "and 2 more" in reason and "code-review.md" in reason


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "ci@example.invalid")
    _git(tmp_path, "config", "user.name", "ci")
    (tmp_path / "docs/reviews").mkdir(parents=True)
    (tmp_path / "docs/reviews/2026-12-01-old-code-review.md").write_text("old\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "checkout", "-q", "-b", "work")
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "code")
    return tmp_path


def test_main_on_a_branch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PR_AUTHOR", raising=False)
    root = _repo(tmp_path)
    assert reviews.main([str(root), "--base", "main"]) == 1
    # Deleting an old review file is not a review.
    _git(root, "rm", "-q", "docs/reviews/2026-12-01-old-code-review.md")
    _git(root, "commit", "-q", "-m", "drop")
    assert reviews.main([str(root), "--base", "main"]) == 1
    (root / "docs/reviews").mkdir(parents=True, exist_ok=True)
    (root / "docs/reviews/2026-12-11-app-code-review.md").write_text("1. ok\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "review")
    assert reviews.main([str(root), "--base", "main"]) == 0


def test_a_bot_s_pull_request_is_not_checked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _repo(tmp_path)
    monkeypatch.setenv("PR_AUTHOR", "dependabot[bot]")
    assert reviews.main([str(root), "--base", "main"]) == 0
    monkeypatch.setenv("PR_AUTHOR", "someone")
    assert reviews.main([str(root), "--base", "main"]) == 1
