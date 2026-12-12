"""The kit's own test: a copy set up with scripts/kit/init.py is a clean project (KIT.md, "Checks")."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_docs import check_todo_files, check_todo_ids  # noqa: E402

KIT = Path(__file__).resolve().parents[3]
PLACEHOLDER = re.compile(r"\{\{[A-Z_]+\}\}")  # ${{ ... }} in the workflows is GitHub's, not ours
IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "node_modules")


def set_up(tmp_path: Path, *extra: str) -> tuple[Path, subprocess.CompletedProcess[str]]:
    repo = tmp_path / "project"
    shutil.copytree(KIT, repo, ignore=IGNORE)
    done = subprocess.run(
        [sys.executable, "scripts/kit/init.py", "--project", "Acme Fleet", "--owner", "Dana",
         "--product", "A web service that tracks delivery vans.", "--security-areas", "sign-in, payments",
         "--date", "2027-01-04", *extra],
        cwd=repo, capture_output=True, text=True, check=False)
    return repo, done


def test_init_fills_every_placeholder_and_removes_the_kit_files(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path)
    assert done.returncode == 0, done.stderr
    assert "Acme Fleet set up from kit version" in done.stdout
    assert "choose about 15" in done.stdout  # the markers left to decide by hand are listed
    for path in repo.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".py", ".sh", ".yml"}:
            assert not PLACEHOLDER.search(path.read_text(encoding="utf-8")), path
    for gone in ("KIT.md", "CHANGELOG.md", "LICENSE", "scripts/kit", ".github/workflows/kit.yml", "kit"):
        assert not (repo / gone).exists(), gone
    assert (repo / "KIT_VERSION").exists()
    assert (repo / "README.md").read_text(encoding="utf-8").startswith("# Acme Fleet\n\nA web service")
    claude = (repo / "CLAUDE.md").read_text(encoding="utf-8")
    assert claude.startswith("# Acme Fleet") and "kit-note" not in claude
    assert "Done 2027-01-04" in (repo / "docs/todo/000-009.md").read_text(encoding="utf-8")


def test_the_new_project_passes_its_document_checks(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path)
    assert done.returncode == 0, done.stderr
    checks = subprocess.run(["bash", "scripts/ci/check-docs.sh"], cwd=repo, capture_output=True, text=True,
                            check=False)
    assert checks.returncode == 0, checks.stdout + checks.stderr


def test_without_team_the_project_is_in_one_person_mode(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path)
    assert done.returncode == 0, done.stderr
    assert not (repo / "docs" / "team.md").exists() and not (repo / ".github" / "CODEOWNERS").exists()
    assert "docs/team.md written" not in done.stdout
    check = subprocess.run([sys.executable, "scripts/ci/team.py", ".", "--check"], cwd=repo, capture_output=True,
                           text=True, check=False)
    assert check.returncode == 0 and "One-person mode" in check.stdout


def test_with_team_the_team_file_is_written_and_team_mode_starts_with_a_second_person(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path, "--team", "--owner-login", "dana-po")
    assert done.returncode == 0, done.stderr
    text = (repo / "docs" / "team.md").read_text(encoding="utf-8")
    assert "| Product owner | `dana-po` |" in text and "owner-login" not in text
    one = subprocess.run([sys.executable, "scripts/ci/team.py", ".", "--check"], cwd=repo, capture_output=True,
                         text=True, check=False)
    assert one.returncode == 0 and "does not say 'Team mode: on'" in one.stdout
    text = text.replace("Team mode: off", "Team mode: on")
    text = text.replace("| Deputy steward | — |", "| Deputy steward | `lee-dev` |")
    text = text.replace("| product-owner | `dana-po` | — |", "| product-owner | `dana-po` | `lee-dev` |")
    (repo / "docs" / "team.md").write_text(text, encoding="utf-8")
    run = [sys.executable, "scripts/ci/team.py", "."]
    assert subprocess.run([*run, "--check"], cwd=repo, capture_output=True, check=False).returncode == 1
    assert subprocess.run([*run, "--write"], cwd=repo, capture_output=True, check=False).returncode == 0
    checks = subprocess.run(["bash", "scripts/ci/check-docs.sh"], cwd=repo, capture_output=True, text=True,
                            check=False)
    assert checks.returncode == 0, checks.stdout + checks.stderr
    assert "Team mode: 2 people" in checks.stdout


def test_team_without_its_template_changes_nothing(tmp_path: Path) -> None:
    repo = tmp_path / "project"
    shutil.copytree(KIT, repo, ignore=IGNORE)
    (repo / "docs" / "team-mode.md").write_text("# Team mode\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "scripts/kit/init.py", "--project", "X", "--owner", "Y", "--product",
                           "Z", "--security-areas", "W", "--team", "--owner-login", "y-login"], cwd=repo,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 1 and "nothing done" in done.stderr
    assert (repo / "KIT.md").exists() and "kit-note" in (repo / "CLAUDE.md").read_text(encoding="utf-8")


def test_team_needs_a_login(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path, "--team")
    assert done.returncode == 2 and "--owner-login" in done.stderr


def test_init_refuses_to_run_twice(tmp_path: Path) -> None:
    repo, done = set_up(tmp_path)
    assert done.returncode == 0
    shutil.copytree(KIT / "scripts" / "kit", repo / "scripts" / "kit")
    again = subprocess.run([sys.executable, "scripts/kit/init.py", "--project", "X", "--owner", "Y",
                            "--product", "Z", "--security-areas", "W"], cwd=repo, capture_output=True,
                           text=True, check=False)
    assert again.returncode == 1 and "already a project" in again.stderr


def test_the_kits_own_todo_list_passes_the_todo_checks() -> None:
    """kit/docs/todo/ follows the rules of a project's docs/todo/ (kit/docs/todo/README.md)."""
    assert check_todo_ids(KIT / "kit") == []
    assert check_todo_files(KIT / "kit") == []
