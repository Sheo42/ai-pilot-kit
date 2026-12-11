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
        (["docs/process.md", "README.md", "KIT_VERSION"], False),
        ([".github/workflows/docs.yml"], True),
        (["src/app.py", "docs/reviews/2026-12-11-sign-in-challenge.md"], True),
        ([], False),
    ],
)
def test_missing_review(files: list[str], fails: bool) -> None:
    assert (reviews.missing_review(files) is not None) == fails


def test_the_message_names_the_code_and_the_file() -> None:
    reason = reviews.missing_review([f"src/m{i}.py" for i in range(7)]) or ""
    assert "src/m0.py" in reason and "and 2 more" in reason and "code-review.md" in reason


def _repo(tmp_path: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "ci@example.invalid")
    git("config", "user.name", "ci")
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("checkout", "-q", "-b", "work")
    (tmp_path / "app.py").write_text("print(1)\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "code")
    return tmp_path


def test_main_on_a_branch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    root = _repo(tmp_path)
    assert reviews.main([str(root), "--base", "main"]) == 1
    monkeypatch.setenv("GITHUB_HEAD_REF", "dependabot/pip/x")
    assert reviews.main([str(root), "--base", "main"]) == 0
