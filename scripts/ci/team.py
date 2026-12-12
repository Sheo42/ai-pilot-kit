#!/usr/bin/env python3
"""Team mode: read docs/team.md, generate CODEOWNERS, check claims.

Team mode (docs/team-mode.md) is on only when docs/team.md exists and names
two or more distinct logins. Otherwise every command here prints that the
project is in one-person mode and exits 0, so a one-person project is never
touched: its own CODEOWNERS, if it wrote one, is neither checked nor
replaced.

Usage: python3 scripts/ci/team.py [repository root] COMMAND
  --check             the team file is valid and .github/CODEOWNERS matches it
  --codeowners        print the CODEOWNERS the team file gives
  --write             write it to .github/CODEOWNERS
  --claims FILE --pr N
                      FILE is the JSON list of open pull requests (the code
                      host's "list pull requests" answer); fails when pull
                      request N claims a to-do ID that an older open pull
                      request also claims ("Claims:" line of the description)
  --waiting           print, for each person, the to-do owners they answer for
                      (used by scripts/ci/todo_view.py)
Standard library only.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

TEAM_FILE = Path("docs") / "team.md"
CODEOWNERS = Path(".github") / "CODEOWNERS"
ROLES = ("product-owner", "business-analyst", "architect", "tester", "developer",
         "security-engineer", "pr-reviewer", "chronicler")
DUTIES = ("Product owner", "Merge steward", "Deputy steward", "Repository settings", "CI runner keeper")
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:/[A-Za-z0-9._-]+)?$")
CODE = re.compile(r"`([^`]+)`")
SLICE = re.compile(r"^(\d+)-(\d+)$")
CLAIMS = re.compile(r"^Claims:[ \t]*(.+)$", re.MULTILINE)
TODO_ID = re.compile(r"TODO-\d{3,}")
EXEMPT = "<!-- claims: exempt -->"
HEADER = "# Generated from docs/team.md by scripts/ci/team.py --write; edit the team file, not this one."


@dataclass
class Role:
    name: str
    owners: list[str]  # logins, or empty for `agent`
    seconds: list[str]
    paths: list[str]


@dataclass
class Team:
    duties: dict[str, str] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    slices: dict[str, dict[str, tuple[int, int]]] = field(default_factory=dict)  # kind -> login -> range
    errors: list[str] = field(default_factory=list)

    @property
    def logins(self) -> set[str]:
        found = set(self.duties.values())
        for role in self.roles.values():
            found.update(role.owners, role.seconds)
        for per_login in self.slices.values():
            found.update(per_login)
        return {login for login in found if login}

    @property
    def active(self) -> bool:
        return len(self.logins) >= 2


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def logins_in(cell: str) -> list[str]:
    return [value.removeprefix("@") for value in CODE.findall(cell)]


def sections(text: str) -> dict[str, list[list[str]]]:
    """Table rows under each `## ` heading: the header row first, the separator left out."""
    found: dict[str, list[list[str]]] = {}
    current = ""
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith("## "):
            current = line[3:].strip()
            found[current] = []
        elif current and line.startswith("|"):
            found[current].append(cells(line))
    return {name: rows[:1] + rows[2:] for name, rows in found.items()}


def parse(text: str) -> Team:
    team = Team()
    tables = sections(text)
    for wanted in ("People and duties", "Roles", "Number slices"):
        if wanted not in tables:
            team.errors.append(f"no '## {wanted}' table")
    for row in tables.get("People and duties", [])[1:]:
        if len(row) < 2:
            continue
        names = logins_in(row[1])
        team.duties[row[0]] = names[0] if names else ""
    for row in tables.get("Roles", [])[1:]:
        if len(row) < 4:
            team.errors.append(f"Roles: row '{row[0]}' needs 4 cells: role, owner, second approver, paths")
            continue
        owner_cell = row[1].strip("` ").lower()
        owners = [] if owner_cell == "agent" else logins_in(row[1])
        team.roles[row[0].strip("` ")] = Role(row[0].strip("` "), owners, logins_in(row[2]), CODE.findall(row[3]))
    slices = tables.get("Number slices", [])
    header = slices[0] if slices else []  # its columns after the first name the kinds of number
    for row in slices[1:]:
        login = (logins_in(row[0]) or [""])[0]
        for kind, value in zip(header[1:], row[1:]):
            match = SLICE.match(value.strip())
            if not value.strip() or value.strip() == "—":
                continue
            if not match:
                team.errors.append(f"Number slices: {login} {kind} '{value}' is not FIRST-LAST")
                continue
            team.slices.setdefault(kind, {})[login] = (int(match.group(1)), int(match.group(2)))
    return team


def validate(team: Team) -> list[str]:
    errors = list(team.errors)
    for duty in DUTIES:
        if not team.duties.get(duty):
            errors.append(f"People and duties: '{duty}' names no login")
    for login in team.logins:
        if not LOGIN.match(login):
            errors.append(f"'{login}' is not a code host login")
    steward, deputy = team.duties.get("Merge steward"), team.duties.get("Deputy steward")
    if steward and steward == deputy:
        errors.append("the deputy steward must be another person than the merge steward")
    for name in ROLES:
        if name not in team.roles:
            errors.append(f"Roles: no row for '{name}'")
    for name, role in team.roles.items():
        if name not in ROLES:
            errors.append(f"Roles: '{name}' is not a role (one of {', '.join(ROLES)})")
        if role.owners:
            if not role.paths:
                errors.append(f"Roles: '{name}' is owned by a person but names no path")
            if len(set(role.owners) | set(role.seconds)) < 2:
                errors.append(f"Roles: '{name}' needs a second approver: the code host refuses an author's "
                              "own approval")
    named: dict[str, str] = {}
    for name, role in team.roles.items():
        for path in role.paths if role.owners else []:
            if path in named:
                errors.append(f"Roles: '{path}' is named by both '{named[path]}' and '{name}'; in CODEOWNERS "
                              "the last line would win and the other owner would never be asked")
            named.setdefault(path, name)
    po = team.roles.get("product-owner")
    if po and team.duties.get("Product owner") not in po.owners:
        errors.append("Roles: the 'product-owner' row must be owned by the Product owner")
    for kind, per_login in team.slices.items():
        spans = sorted((first, last, login) for login, (first, last) in per_login.items())
        for first, last, login in spans:
            if first > last:
                errors.append(f"Number slices: {login} {kind} starts after it ends")
        for (_, last_a, login_a), (first_b, _, login_b) in zip(spans, spans[1:]):
            if first_b <= last_a:
                errors.append(f"Number slices: {kind} of {login_a} and {login_b} overlap")
    return errors


def specificity(path: str) -> tuple[int, int, str]:
    """General lines first: in CODEOWNERS the last matching line wins."""
    return (path.rstrip("/").count("/") + (0 if "*" in path else 1), len(path), path)


def codeowners(team: Team) -> str:
    po = team.duties["Product owner"]
    lines = [HEADER, "", f"* @{po}"]
    entries: list[tuple[str, list[str]]] = []
    for name in ROLES:
        role = team.roles.get(name)
        if role is None or not role.owners:
            continue  # a role owned by `agent`: its agent review covers it
        owners = list(dict.fromkeys(role.owners + role.seconds))
        entries += [(path, owners) for path in role.paths]
    for path, owners in sorted(entries, key=lambda entry: specificity(entry[0])):
        pattern = path if path.startswith("/") or path.startswith("*") else "/" + path
        lines.append(f"{pattern} " + " ".join(f"@{owner}" for owner in owners))
    return "\n".join(lines) + "\n"


def load(root: Path) -> Team | None:
    path = root / TEAM_FILE
    if not path.exists():
        return None
    return parse(path.read_text(encoding="utf-8"))


def claimed(body: str | None) -> set[str]:
    if not body or EXEMPT in body:
        return set()
    found: set[str] = set()
    for match in CLAIMS.finditer(body):
        found.update(TODO_ID.findall(match.group(1)))
    return found


def check_claims(pulls: list[dict], number: int) -> list[str]:
    mine = next((pull for pull in pulls if pull.get("number") == number), None)
    if mine is None:
        return []
    ids = claimed(mine.get("body"))
    errors = []
    for other in pulls:
        if other.get("number", 0) >= number:
            continue  # the newer pull request is the one that fails
        both = sorted(ids & claimed(other.get("body")))
        if both:
            errors.append(f"pull request #{number} claims {', '.join(both)}, already claimed by the older "
                          f"pull request #{other['number']}")
    return errors


def waiting(team: Team) -> dict[str, set[str]]:
    """Login -> the to-do Owner values that login answers for: the roles they own, `product-owner`."""
    people: dict[str, set[str]] = {}
    for name, role in team.roles.items():
        for owner in role.owners:
            people.setdefault(owner, set()).add(name)
    return people


def main(argv: list[str]) -> int:
    args = list(argv)
    root = Path(".")
    if args and not args[0].startswith("--"):
        root = Path(args.pop(0))
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    command = args[0]
    if command not in ("--check", "--codeowners", "--write", "--claims", "--waiting"):
        print(f"unknown command {command}", file=sys.stderr)
        return 2
    team = load(root)
    if team is None or not team.active:
        named = 0 if team is None else len(team.logins)
        print(f"One-person mode: docs/team.md {'is absent' if team is None else f'names {named} login(s)'}; "
              "team mode needs two or more. Nothing checked.")
        return 0
    if command == "--claims":
        try:
            source = Path(args[args.index("--claims") + 1])
            number = int(args[args.index("--pr") + 1])
        except (ValueError, IndexError):
            print("--claims needs FILE and --pr N", file=sys.stderr)
            return 2
        errors = check_claims(json.loads(source.read_text(encoding="utf-8")), number)
        for error in errors:
            print(f"Claims: {error}", file=sys.stderr)
        return 1 if errors else 0
    errors = validate(team)
    if errors:
        for error in errors:
            print(f"{TEAM_FILE}: {error}", file=sys.stderr)
        return 1
    if command == "--codeowners":
        sys.stdout.write(codeowners(team))
    elif command == "--write":
        (root / CODEOWNERS).parent.mkdir(parents=True, exist_ok=True)
        (root / CODEOWNERS).write_text(codeowners(team), encoding="utf-8")
        print(f"Wrote {CODEOWNERS}.")
    elif command == "--check":
        path = root / CODEOWNERS
        if not path.exists() or path.read_text(encoding="utf-8") != codeowners(team):
            print(f"{CODEOWNERS} does not match {TEAM_FILE}: run python3 scripts/ci/team.py --write",
                  file=sys.stderr)
            return 1
        print(f"Team mode: {len(team.logins)} people; {TEAM_FILE} and {CODEOWNERS} agree.")
    elif command == "--waiting":
        for login, owners in sorted(waiting(team).items()):
            print(f"{login}: {', '.join(sorted(owners))}")
    else:
        print(f"unknown command {command}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
