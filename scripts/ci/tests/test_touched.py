"""Tests of the "Architecture touched" diagram (scripts/ci/touched.py)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import links
import touched

PARTS = (
    "# Parts\n\nSome words.\n\n| Part | Paths | Uses |\n|---|---|---|\n"
    "| Web app | `web/**` | API |\n"
    "| API | `api/**`, `api/openapi.yaml` | Database |\n"
    "| Database | `api/db/**`, `migrations/` | — |\n"
    "| Documents | `docs/**`, `*.md` | — |\n"
    "\n| Part | Paths | Uses |\n|---|---|---|\n| Not read | `x/**` | — |\n"
)


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def parts(tmp_path: Path) -> list[touched.Part]:
    write(tmp_path, "docs/architecture/parts.md", PARTS)
    found, errors = touched.read_parts(tmp_path)
    assert errors == []
    return found


def test_reads_the_first_parts_table_only(parts: list[touched.Part]) -> None:
    assert [part.name for part in parts] == ["Web app", "API", "Database", "Documents"]
    assert parts[1].paths == ["api/**", "api/openapi.yaml"]
    assert parts[0].uses == ["API"] and parts[2].uses == []


@pytest.mark.parametrize(
    ("pattern", "path", "matches"),
    [
        ("web/**", "web/src/app.ts", True),
        ("web/**", "website/app.ts", False),
        ("*.md", "README.md", True),
        ("*.md", "docs/README.md", False),
        ("docs/**/*.md", "docs/a.md", True),
        ("docs/**/*.md", "docs/a/b/c.md", True),
        ("migrations/", "migrations/0001_init.sql", True),
        ("api/v?.yaml", "api/v1.yaml", True),
        ("api/v?.yaml", "api/v10.yaml", False),
        ("a+b/[x].py", "a+b/[x].py", True),  # regex signs are plain characters
    ],
)
def test_glob(pattern: str, path: str, matches: bool) -> None:
    assert bool(touched.glob_regex(pattern).fullmatch(path)) is matches


def test_the_longest_pattern_wins(parts: list[touched.Part]) -> None:
    assert touched.owner(parts, "api/db/schema.sql").name == "Database"
    assert touched.owner(parts, "api/routes.py").name == "API"
    assert touched.owner(parts, "spikes/try.py") is None


def test_render_colours_touched_parts_and_lists_orphans(parts: list[touched.Part]) -> None:
    out = touched.render(parts, ["api/routes.py", "api/db/schema.sql", "api/routes.py", "spikes/try.py"])
    assert "Touched: API (1 file), Database (1 file); in no part: 1 file." in out
    assert "flowchart TB" in out
    assert 'part_API["✎ API · 1 file"]' in out
    assert 'part_Web_app["Web app"]' in out  # untouched, no sign
    assert "part_Web_app --> part_API" in out and "part_API --> part_Database" in out
    assert 'no_part["✘ In no part · 1 file"]' in out
    assert "class part_API,part_Database touched" in out
    assert "class no_part missing" in out
    assert "- **In no part**: `spikes/try.py`" in out
    assert "Not read" not in out


def test_render_without_parts_or_files(tmp_path: Path, parts: list[touched.Part]) -> None:
    assert "No parts yet" in touched.render([], ["a.py"])
    assert "No file changed." in touched.render(parts, [])


def test_big_system_draws_touched_parts_and_neighbours(
    monkeypatch: pytest.MonkeyPatch, parts: list[touched.Part]
) -> None:
    monkeypatch.setattr(touched, "MAX_PARTS", 3)
    out = touched.render(parts, ["api/routes.py"])
    assert "part_API[" in out and "part_Web_app[" in out and "part_Database[" in out
    assert "part_Documents[" not in out


def test_check_reports_bad_rows(tmp_path: Path) -> None:
    write(
        tmp_path,
        "docs/architecture/parts.md",
        "| Part | Paths | Uses |\n|---|---|---|\n| A | `a/**` | B, A |\n| A | a/** | — |\n| | `c/**` | — |\n",
    )
    _, errors = touched.read_parts(tmp_path)
    assert any("uses B, which is no part" in e for e in errors)
    assert any("uses itself" in e for e in errors)
    assert any("part A is named twice" in e for e in errors)
    assert any("part A has no path" in e for e in errors)
    assert any("a row with no part name" in e for e in errors)
    assert touched.main([str(tmp_path), "--check"]) == 1


def test_check_reports_a_file_without_the_table(tmp_path: Path) -> None:
    write(tmp_path, "docs/architecture/parts.md", "# Parts\n\nNo table.\n")
    expected = "docs/architecture/parts.md: no table with the columns Part, Paths, Uses"
    assert touched.read_parts(tmp_path)[1] == [expected]


def test_no_parts_file_passes_the_check(tmp_path: Path) -> None:
    assert touched.main([str(tmp_path), "--check"]) == 0


def test_the_project_table_is_valid() -> None:
    root = Path(__file__).resolve().parents[3]
    parts, errors = touched.read_parts(root)
    assert errors == [] and parts, "docs/architecture/parts.md is missing or has no parts"


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)  # noqa: S603, S607


def test_base_reads_the_branch_changes_from_git(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(tmp_path, "docs/architecture/parts.md", PARTS)
    write(tmp_path, "api/old.py", "x\n")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", "add", ".")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "base")
    git(tmp_path, "checkout", "-qb", "work")
    (tmp_path / "web").mkdir()
    git(tmp_path, "mv", "api/old.py", "web/new.py")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "move")
    assert touched.main([str(tmp_path), "--base", "main"]) == 0
    assert "Touched: Web app (1 file), API (1 file)." in capsys.readouterr().out  # a move touches both ends
    assert touched.main([str(tmp_path), "--base", "no-such-ref"]) == 1


def test_usage_errors() -> None:
    assert touched.main(["--base"]) == 2
    assert touched.main(["--check", "--base", "main"]) == 2
    assert touched.main(["--check", "--update-pr"]) == 2


def test_splice_adds_then_replaces_the_section() -> None:
    first = touched.splice("What it does.\n", "## Architecture touched\n\nOne\n")
    assert first == f"What it does.\n\n{touched.START}\n## Architecture touched\n\nOne\n{touched.END}\n"
    edited = first + "\nMerge summary added later.\n"
    second = touched.splice(edited, "## Architecture touched\n\nTwo\n")
    assert "One" not in second and "Two" in second
    assert second.endswith("\nMerge summary added later.\n")  # the rest is left as it is
    assert touched.splice("", "S") == f"{touched.START}\nS\n{touched.END}\n"


@pytest.mark.parametrize(
    "broken",
    [
        "{S}\nold diagram\nHandoff note.\n",  # END deleted by an edit
        "Text.\n{E}\nQuoted old block.\n{S}\nold\n",  # END before START
        "{S}\nold\n{E}\nHandoff note.\n{S}\nold\n{E}\n",  # the block pasted twice
    ],
)
def test_splice_repairs_broken_markers_without_losing_text(broken: str) -> None:
    body = broken.replace("{S}", touched.START).replace("{E}", touched.END)
    once = touched.splice(body, "New")
    twice = touched.splice(once + "Added after.\n", "Newer")
    for text in ("Handoff note.", "Quoted old block.", "Text."):
        assert (text in body) == (text in twice)  # nothing written by hand is lost
    assert once.count(touched.START) == once.count(touched.END) == 1
    assert twice.count(touched.START) == twice.count(touched.END) == 1  # no growth at each push
    assert "Newer" in twice and "New\n" not in twice and twice.endswith("Added after.\n")


def test_check_reports_parts_drawn_in_one_box(tmp_path: Path) -> None:
    write(
        tmp_path,
        "docs/architecture/parts.md",
        "| Part | Paths | Uses |\n|---|---|---|\n| Front end | `a/**` | — |\n| Front-end | `b/**` | — |\n",
    )
    errors = touched.read_parts(tmp_path)[1]
    assert errors == ["docs/architecture/parts.md:4: part Front-end would be drawn in the box of Front end"]


def test_too_big_names_the_parts_table(monkeypatch: pytest.MonkeyPatch, parts: list[touched.Part]) -> None:
    monkeypatch.setattr(links, "MAX_EDGES", 0)
    assert "fewer parts or fewer arrows in `docs/architecture/parts.md`" in touched.render(parts, ["web/a.ts"])


def test_update_pr_reads_then_patches_the_description(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    event = tmp_path / "event.json"
    event.write_text('{"pull_request": {"number": 7}}', encoding="utf-8")
    env = {
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_REPOSITORY": "o/r",
        "GITHUB_TOKEN": "t",
        "GITHUB_API_URL": "https://api.test",
    }
    calls: list[tuple[str, str, bytes | None]] = []

    class Response:
        def __init__(self, body: bytes) -> None:
            self.body = body

        def __enter__(self) -> Response:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self, *args: object) -> bytes:
            return self.body

    def urlopen(request: touched.urllib.request.Request, timeout: int) -> Response:
        calls.append((request.get_method(), request.full_url, request.data))
        return Response(b'{"body": "Text"}')

    monkeypatch.setattr(touched.urllib.request, "urlopen", urlopen)
    touched.update_pr("## Architecture touched\n", env)
    assert [(method, url) for method, url, _ in calls] == [
        ("GET", "https://api.test/repos/o/r/pulls/7"),
        ("PATCH", "https://api.test/repos/o/r/pulls/7"),
    ]
    assert touched.START in touched.json.loads(calls[1][2])["body"]


def test_update_pr_sends_the_token_over_https_only(tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text('{"pull_request": {"number": 7}}', encoding="utf-8")
    env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t"}
    with pytest.raises(ValueError, match="https"):
        touched.update_pr("S", {**env, "GITHUB_API_URL": "http://api.test"})
