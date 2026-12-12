"""Tests of scripts/ci/team.py and of team mode in the to-do view and the usage report (docs/team-mode.md)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import team
import todo_view
import usage

KIT = Path(__file__).resolve().parents[3]
TEMPLATE = re.compile(r"<!-- team-template -->\n```markdown\n(.*?)```\n<!-- /team-template -->", re.DOTALL)


def template() -> str:
    found = TEMPLATE.search((KIT / "docs" / "team-mode.md").read_text(encoding="utf-8"))
    assert found, "docs/team-mode.md lost its team template"
    return found.group(1)


def two_people() -> str:
    """The template with a second person as deputy, second approver and business analyst."""
    text = template().replace("owner-login", "login-a")
    text = text.replace("| Deputy steward | — |", "| Deputy steward | `login-b` |")
    text = text.replace("| product-owner | `login-a` | — |", "| product-owner | `login-a` | `login-b` |")
    text = text.replace("| business-analyst | agent | — |", "| business-analyst | `login-b` | `login-a` |")
    text = text.replace("| security-engineer | agent | — | `docs/security/` |",
                        "| security-engineer | `login-b` | `login-a` | `docs/security/`, `docs/requirements/auth/` |")
    return text + "| `login-b` | 2000-2999 | 200-299 | 200-299 |\n"


def write_team(root: Path, text: str) -> None:
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "team.md").write_text(text, encoding="utf-8")


def test_the_template_names_one_person_so_team_mode_is_off() -> None:
    parsed = team.parse(template())
    assert parsed.logins == {"owner-login"} and not parsed.active
    assert parsed.errors == []


def test_two_people_turn_team_mode_on_and_the_file_is_valid() -> None:
    parsed = team.parse(two_people())
    assert parsed.active
    assert team.validate(parsed) == []
    assert parsed.slices["To-do"] == {"login-a": (1000, 1999), "login-b": (2000, 2999)}


def test_validate_names_each_broken_rule() -> None:
    text = two_people().replace("| Deputy steward | `login-b` |", "| Deputy steward | `login-a` |")
    text = text.replace("| business-analyst | `login-b` | `login-a` |", "| business-analyst | `login-b` | — |")
    text = text.replace("| `login-b` | 2000-2999 |", "| `login-b` | 1500-2999 |")
    text = text.replace("| chronicler | agent |", "| chronicle | agent |")
    errors = "\n".join(team.validate(team.parse(text)))
    assert "deputy steward must be another person" in errors
    assert "'business-analyst' needs a second approver" in errors
    assert "To-do of login-a and login-b overlap" in errors
    assert "no row for 'chronicler'" in errors and "'chronicle' is not a role" in errors


def test_codeowners_puts_the_catch_all_first_and_specific_paths_last() -> None:
    owners = team.codeowners(team.parse(two_people())).splitlines()
    assert owners[0].startswith("# Generated from docs/team.md")
    assert owners[2] == "* @login-a"
    lines = owners[3:]
    assert "/docs/requirements/ @login-b @login-a" in lines
    assert lines.index("/docs/requirements/ @login-b @login-a") < lines.index(
        "/docs/requirements/auth/ @login-b @login-a")
    assert not any("traceability" in line for line in lines)  # tester is `agent`: no line


def test_one_person_mode_checks_nothing_and_keeps_a_hand_written_codeowners(tmp_path: Path, capsys) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "CODEOWNERS").write_text("* @someone\n", encoding="utf-8")
    assert team.main([str(tmp_path), "--check"]) == 0
    assert "One-person mode: docs/team.md is absent" in capsys.readouterr().out
    write_team(tmp_path, template())
    assert team.main([str(tmp_path), "--write"]) == 0
    assert "names 1 login" in capsys.readouterr().out
    assert (tmp_path / ".github" / "CODEOWNERS").read_text(encoding="utf-8") == "* @someone\n"


def test_check_fails_until_codeowners_is_written(tmp_path: Path, capsys) -> None:
    write_team(tmp_path, two_people())
    assert team.main([str(tmp_path), "--check"]) == 1
    assert "does not match" in capsys.readouterr().err
    assert team.main([str(tmp_path), "--write"]) == 0
    assert team.main([str(tmp_path), "--check"]) == 0


def pull(number: int, body: str | None) -> dict:
    return {"number": number, "body": body}


def test_claims_fail_the_newer_pull_request_only(tmp_path: Path) -> None:
    pulls = [pull(12, "Claims: TODO-1012, TODO-1013"), pull(9, "Text\n\nClaims: TODO-1013"), pull(7, None)]
    assert team.check_claims(pulls, 12) == [
        "pull request #12 claims TODO-1013, already claimed by the older pull request #9"]
    assert team.check_claims(pulls, 9) == []
    exempt = [pull(12, "Claims: TODO-1013\n<!-- claims: exempt -->"), pull(9, "Claims: TODO-1013")]
    assert team.check_claims(exempt, 12) == []
    assert team.check_claims([pull(12, "Covers TODO-1013")], 12) == []  # only the Claims line counts
    write_team(tmp_path, two_people())
    (tmp_path / "pulls.json").write_text(json.dumps(pulls), encoding="utf-8")
    assert team.main([str(tmp_path), "--claims", str(tmp_path / "pulls.json"), "--pr", "12"]) == 1
    assert team.main([str(tmp_path), "--claims", str(tmp_path / "pulls.json"), "--pr", "9"]) == 0


HEADER = "| ID | Item | Category | Priority | Owner | Blocked by | Status | Where |\n|---|---|---|---|---|---|---|---|\n"
ROWS = (
    "| TODO-1000 | Approve the scope | Decision | P1 | product-owner | — | Open | — |\n"
    "| TODO-1001 | Write the sign-in requirements | Requirements | P2 | business-analyst | — | Open | — |\n"
    "| TODO-1002 | Split into items | Architecture | P2 | architect | TODO-1001 | Not started | — |\n"
    "| TODO-1003 | Old item | Process | P3 | architect | — | Done 2027-01-02 | — |\n"
)


def todo_repo(root: Path) -> None:
    (root / "docs" / "todo").mkdir(parents=True)
    (root / "docs" / "todo" / "1000-1009.md").write_text(f"# To-do\n\n{HEADER}{ROWS}", encoding="utf-8")


def test_the_todo_view_is_unchanged_in_one_person_mode(tmp_path: Path, capsys) -> None:
    todo_repo(tmp_path)
    expected = todo_view.render(todo_view.all_items(tmp_path), "product-owner")
    write_team(tmp_path, template())  # one person: still one-person mode
    assert todo_view.main([str(tmp_path), "--owner", "product-owner"]) == 0
    assert capsys.readouterr().out == expected


def test_the_todo_view_has_one_waiting_block_per_person_in_team_mode(tmp_path: Path, capsys) -> None:
    todo_repo(tmp_path)
    write_team(tmp_path, two_people())
    assert todo_view.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1 waiting on login-a, 1 waiting on login-b, 1 team work" in out
    login_a = out.split("## Waiting on login-a")[1].split("##")[0]
    login_b = out.split("## Waiting on login-b")[1].split("##")[0]
    assert "TODO-1000" in login_a and "TODO-1001" in login_b
    assert "TODO-1002" in out.split("## Team work")[1]  # architect is `agent`
    assert todo_view.main([str(tmp_path), "--owner", "login-b", "--open"]) == 0
    only = capsys.readouterr().out
    assert "## Waiting on login-b" in only and "## Waiting on login-a" not in only and "## Done" not in only


RECORD = "<!-- usage: role=builder model=claude-opus-5-5 read=1000000 written=0 output=0 input=0 source=session{} -->\n"


def journal(root: Path, person: str) -> Path:
    folder = root / "docs" / "chronicle" / "journal"
    folder.mkdir(parents=True)
    (folder / "2027-01-05-a.md").write_text(RECORD.format(person), encoding="utf-8")
    return folder


def test_usage_records_carry_a_person_and_the_report_counts_by_person(tmp_path: Path) -> None:
    records = list(usage.entry_records(journal(tmp_path, " person=login-b")))
    assert records[0].person == "login-b"
    assert "person=login-b" in records[0].comment()
    assert "| Person |" in usage.report(records) and "| login-b |" in usage.report(records)


def test_usage_report_has_no_person_table_without_people(tmp_path: Path) -> None:
    records = list(usage.entry_records(journal(tmp_path, "")))
    assert records[0].person == "" and "person=" not in records[0].comment()
    assert "| Person |" not in usage.report(records)


@pytest.mark.parametrize("args", [["--check"], ["--codeowners"], ["--waiting"]])
def test_every_command_passes_without_a_team_file(tmp_path: Path, args: list[str]) -> None:
    assert team.main([str(tmp_path), *args]) == 0


def test_owner_name_counts_as_product_owner_and_cells_may_name_several_roles(tmp_path: Path, capsys,
                                                                             monkeypatch) -> None:
    todo_repo(tmp_path)
    extra = ("| TODO-1004 | Decide hosting | Decision | P1 | Dana | — | Open | — |\n"
             "| TODO-1005 | Review the threat model | Security | P2 | architect, security-engineer | — | Open | — |\n")
    path = tmp_path / "docs" / "todo" / "1000-1009.md"
    path.write_text(path.read_text(encoding="utf-8") + extra, encoding="utf-8")
    write_team(tmp_path, two_people())
    monkeypatch.setenv("TODO_OWNER", "Dana")
    assert todo_view.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "TODO-1004" in out.split("## Waiting on login-a")[1].split("##")[0]
    assert "TODO-1005" in out.split("## Waiting on login-b")[1].split("##")[0]


def test_an_unknown_login_fails_the_todo_view(tmp_path: Path, capsys) -> None:
    todo_repo(tmp_path)
    write_team(tmp_path, two_people())
    assert todo_view.main([str(tmp_path), "--owner", "product-owner"]) == 2
    assert "names no role owner" in capsys.readouterr().err


def test_a_path_named_by_two_roles_is_refused() -> None:
    text = two_people().replace("`docs/security/`, `docs/requirements/auth/`", "`docs/requirements/`")
    assert any("named by both 'business-analyst' and 'security-engineer'" in error
               for error in team.validate(team.parse(text)))


def test_an_empty_claims_line_claims_nothing() -> None:
    assert team.claimed("Claims:\nSee TODO-1013 for context") == set()


def test_an_unknown_command_fails_in_both_modes(tmp_path: Path) -> None:
    assert team.main([str(tmp_path), "--chek"]) == 2
    write_team(tmp_path, two_people())
    assert team.main([str(tmp_path), "--chek"]) == 2
