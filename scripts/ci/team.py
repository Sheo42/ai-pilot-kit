#!/usr/bin/env python3
"""Team mode: read docs/team.md, generate CODEOWNERS, check claims and owners.

Team mode (docs/team-mode.md) is on only when docs/team.md exists and says
`Team mode: on`. Otherwise every command here prints that the project is in
one-person mode and exits 0, so a one-person project is never touched: its
own CODEOWNERS, if it wrote one, is neither checked nor replaced. A team
file that says on and names fewer than two people fails --check.

Usage: python3 scripts/ci/team.py [repository root] COMMAND
  --check             the team file is valid, .github/CODEOWNERS matches it,
                      and every open to-do row is owned by a role of the file
  --codeowners        print the CODEOWNERS the team file gives
  --write             write it to .github/CODEOWNERS
  --deciders BASE     for the files changed since BASE (git diff BASE...HEAD),
                      print who may approve each group of files: the logins
                      CODEOWNERS names for them
  --claims FILE --pr N
                      FILE is the JSON list of open pull requests (the code
                      host's "list pull requests" answer); fails when pull
                      request N claims no to-do item (`Claims: TODO-NNN`, or
                      the exempt marker; a bot's pull request is not checked),
                      or claims one another open pull request also claims
  --waiting           print, for each person, the to-do owners they answer for
                      (used by scripts/ci/todo_view.py)
Standard library only.
"""

from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

TEAM_FILE = Path("docs") / "team.md"
CODEOWNERS = Path(".github") / "CODEOWNERS"
ROLES = ("product-owner", "business-analyst", "architect", "tester", "developer",
         "security-engineer", "pr-reviewer", "chronicler")
SHARED = "shared"  # files every pull request touches: any one person may approve them
EVERYONE = "everyone"
DUTIES = ("Product owner", "Merge steward", "Deputy steward", "Repository settings", "CI runner keeper")
COMMANDS = ("--check", "--codeowners", "--write", "--deciders", "--claims", "--waiting")
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?(?:/[A-Za-z0-9._-]+)?$")
CODE = re.compile(r"`([^`]+)`")
MODE = re.compile(r"^Team mode:\s*(on|off)\s*\.?\s*$", re.MULTILINE | re.IGNORECASE)
SLICE = re.compile(r"^(\d+)-(\d+)$")
# A claim line: "Claims: TODO-1012, TODO-1013", also after a list mark or in bold, in any letter case.
CLAIMS = re.compile(r"^[ \t]*(?:[-*+>][ \t]+)?[*_]{0,2}claims[ \t]*:[ \t]*[*_]{0,2}[ \t]*(.+)$",
                    re.MULTILINE | re.IGNORECASE)
TODO_ID = re.compile(r"TODO-\d{3,}")
EXEMPT = "<!-- claims: exempt -->"
HEADER = "# Generated from docs/team.md by scripts/ci/team.py --write; edit the team file, not this one."
EMPTY = ("", "—", "-")


@dataclass
class Role:
    name: str
    owners: list[str]  # logins; empty for `agent`; [EVERYONE] for the shared row
    seconds: list[str]
    paths: list[str]


@dataclass
class Team:
    declared: str = ""  # "on", "off", or "" when the file has no "Team mode:" line
    duties: dict[str, str] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    slices: dict[str, dict[str, list[tuple[int, int]]]] = field(default_factory=dict)  # kind -> login -> ranges
    errors: list[str] = field(default_factory=list)

    @property
    def logins(self) -> set[str]:
        found = set(self.duties.values())
        for role in self.roles.values():
            found.update(role.owners, role.seconds)
        for per_login in self.slices.values():
            found.update(per_login)
        return {login for login in found if login and login != EVERYONE}

    @property
    def active(self) -> bool:
        """On only when the file says so and names two people; --check fails a file that says on with fewer."""
        return self.declared == "on" and len(self.logins) >= 2


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def people_in(cell: str, where: str, errors: list[str], allowed: tuple[str, ...] = ()) -> list[str]:
    """The backticked logins of a cell, lower case; any other text is an error, except the words allowed."""
    text = cell.strip()
    bare = text.strip("` ").lower()
    if text in EMPTY or bare in allowed:
        return [bare] if bare in allowed and bare != "agent" else []
    found = [value.strip().removeprefix("@").lower() for value in CODE.findall(text)]
    left = CODE.sub("", text).replace(",", "").strip()
    if left or not found:
        errors.append(f"{where}: '{text}' is not a list of backticked logins")
    for login in found:
        if login in ("agent", EVERYONE) or not LOGIN.match(login):
            errors.append(f"{where}: '{login}' is not a code host login")
    return found


def paths_in(cell: str, where: str, errors: list[str]) -> list[str]:
    text = cell.strip()
    if text in EMPTY:
        return []
    if CODE.sub("", text).replace(",", "").strip():
        errors.append(f"{where}: every path is written in backticks, comma-separated: '{text}'")
    return CODE.findall(text)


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
    modes = MODE.findall(text)
    team.declared = modes[0].lower() if len(modes) == 1 else ""
    if len(modes) > 1:
        team.errors.append("more than one 'Team mode:' line")
    tables = sections(text)
    for wanted in ("People and duties", "Roles", "Number slices"):
        if wanted not in tables:
            team.errors.append(f"no '## {wanted}' table")
    for row in tables.get("People and duties", [])[1:]:
        if len(row) < 2:
            continue
        if row[0] in team.duties:
            team.errors.append(f"People and duties: '{row[0]}' has two rows")
        names = people_in(row[1], f"People and duties, {row[0]}", team.errors)
        team.duties[row[0]] = names[0] if names else ""
    for row in tables.get("Roles", [])[1:]:
        name = row[0].strip("` ")
        if len(row) < 4:
            team.errors.append(f"Roles: row '{name}' needs 4 cells: role, owner, second approver, paths")
            continue
        if name in team.roles:
            team.errors.append(f"Roles: '{name}' has two rows")
        allowed = (EVERYONE,) if name == SHARED else ("agent",)
        owners = people_in(row[1], f"Roles, {name}, owner", team.errors, allowed)
        seconds = people_in(row[2], f"Roles, {name}, second approver", team.errors)
        team.roles[name] = Role(name, owners, seconds, paths_in(row[3], f"Roles, {name}, paths", team.errors))
    slices = tables.get("Number slices", [])
    header = slices[0] if slices else []  # its columns after the first name the kinds of number
    for row in slices[1:]:
        login = (people_in(row[0], "Number slices", team.errors) or [""])[0]
        for kind, value in zip(header[1:], row[1:]):
            for part in (piece.strip() for piece in value.split(",")):
                if part in EMPTY:
                    continue
                match = SLICE.match(part)
                if not match:
                    team.errors.append(f"Number slices: {login} {kind} '{part}' is not FIRST-LAST")
                    continue
                team.slices.setdefault(kind, {}).setdefault(login, []).append((int(match.group(1)),
                                                                              int(match.group(2))))
    return team


def validate(team: Team) -> list[str]:
    errors = list(team.errors)
    if team.declared != "on":
        return errors
    if len(team.logins) < 2:
        errors.append(f"says 'Team mode: on' but names {len(team.logins)} person: team mode needs two or more")
    for duty in DUTIES:
        if not team.duties.get(duty):
            errors.append(f"People and duties: '{duty}' names no login (the deputy steward is required too)")
    steward, deputy = team.duties.get("Merge steward"), team.duties.get("Deputy steward")
    if steward and steward == deputy:
        errors.append("the deputy steward must be another person than the merge steward")
    for name in ROLES:
        if name not in team.roles:
            errors.append(f"Roles: no row for '{name}'")
    for name, role in team.roles.items():
        if name not in ROLES and name != SHARED:
            errors.append(f"Roles: '{name}' is not a role (one of {', '.join(ROLES)}, or '{SHARED}')")
        if role.owners and role.owners != [EVERYONE]:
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
        spans = sorted((first, last, login) for login, ranges in per_login.items() for first, last in ranges)
        for first, last, login in spans:
            if first > last:
                errors.append(f"Number slices: {login} {kind} {first}-{last} starts after it ends")
        for (_, last_a, login_a), (first_b, last_b, login_b) in zip(spans, spans[1:]):
            if first_b <= last_a:
                errors.append(f"Number slices: {kind} of {login_a} and {login_b} overlap at {first_b}")
    return errors


def specificity(path: str) -> tuple[int, int, str]:
    """General lines first: in CODEOWNERS the last matching line wins."""
    return (path.rstrip("/").count("/") + (0 if "*" in path else 1), len(path), path)


def approvers(team: Team, role: Role) -> list[str]:
    if role.owners == [EVERYONE]:
        return sorted(team.logins)
    return list(dict.fromkeys(role.owners + role.seconds))


def lines(team: Team) -> list[tuple[str, list[str]]]:
    """(pattern, approvers) in file order: the catch-all first, the most specific path last."""
    po = team.roles.get("product-owner")
    catch_all = approvers(team, po) if po else [team.duties["Product owner"]]
    entries: list[tuple[str, list[str]]] = []
    for name in (*ROLES, SHARED):
        role = team.roles.get(name)
        if role is None or not role.owners:
            continue  # a role owned by `agent`: its agent review covers it, the catch-all names who approves
        entries += [(path, approvers(team, role)) for path in role.paths]
    found = [("*", catch_all)]
    for path, owners in sorted(entries, key=lambda entry: specificity(entry[0])):
        found.append((path if path.startswith(("/", "*")) else "/" + path, owners))
    return found


def codeowners(team: Team) -> str:
    text = [HEADER, ""] + [f"{pattern} " + " ".join(f"@{owner}" for owner in owners)
                           for pattern, owners in lines(team)]
    return "\n".join(text) + "\n"


def matches(pattern: str, path: str) -> bool:
    """CODEOWNERS matching for the patterns team.py writes: `*`, a folder ending in `/`, a file, a glob."""
    if pattern == "*":
        return True
    anchored = pattern.lstrip("/")
    if anchored.endswith("/"):
        return path.startswith(anchored)
    return fnmatch.fnmatch(path, anchored) or path == anchored


def deciders(team: Team, changed: list[str]) -> dict[tuple[str, ...], list[str]]:
    """Who may approve each group of changed files: the last CODEOWNERS line that matches each file."""
    found: dict[tuple[str, ...], list[str]] = {}
    ordered = lines(team)
    for path in changed:
        owners = next(owners for pattern, owners in reversed(ordered) if matches(pattern, path))
        found.setdefault(tuple(owners), []).append(path)
    return found


def load(root: Path) -> Team | None:
    path = root / TEAM_FILE
    if not path.exists():
        return None
    return parse(path.read_text(encoding="utf-8"))


def claimed(body: str | None) -> set[str]:
    if not body:
        return set()
    found: set[str] = set()
    for match in CLAIMS.finditer(body):
        found.update(TODO_ID.findall(match.group(1)))
    return found


def is_bot(pull: dict) -> bool:
    """A pull request a bot opened (a dependency update) claims nothing and is not checked."""
    user = pull.get("user") or {}
    return user.get("type") == "Bot" or str(user.get("login", "")).endswith("[bot]")


def check_claims(pulls: list[dict], number: int) -> list[str]:
    """The run of pull request `number` fails when it claims nothing, or an item another open one claims."""
    mine = next((pull for pull in pulls if pull.get("number") == number), None)
    if mine is None or EXEMPT in (mine.get("body") or "") or is_bot(mine):
        return []
    ids = claimed(mine.get("body"))
    if not ids:
        return [f"pull request #{number} claims no to-do item: add a line 'Claims: TODO-NNN' to its "
                f"description, or '{EXEMPT}' to a challenge pull request (docs/team-mode.md, section 4)"]
    errors = []
    for other in pulls:
        if other.get("number") == number or EXEMPT in (other.get("body") or ""):
            continue
        both = sorted(ids & claimed(other.get("body")))
        if both:
            errors.append(f"pull request #{number} claims {', '.join(both)}, also claimed by the open pull "
                          f"request #{other['number']}: one of them drops the claim")
    return errors


def waiting(team: Team) -> dict[str, set[str]]:
    """Login -> the to-do Owner values that login answers for; every person of the file has an entry."""
    people: dict[str, set[str]] = {login: set() for login in team.logins}
    for name, role in team.roles.items():
        for owner in role.owners:
            if owner != EVERYONE:
                people.setdefault(owner, set()).add(name)
    return people


def owner_errors(root: Path, team: Team) -> list[str]:
    """Open to-do rows whose Owner names no role of the team file (the owner's name counts as product-owner)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import todo_view  # noqa: PLC0415  (todo_view imports this module)

    known = set(team.roles) | {"product-owner"}
    errors = []
    for item in todo_view.all_items(root):
        if item.closed is not None:
            continue
        unknown = sorted(todo_view.owners_of(item, todo_view.owner_name()) - known)
        if unknown:
            errors.append(f"{item.path.name}: {item.id}: Owner {', '.join(unknown)} is not a role of {TEAM_FILE}")
    return errors


def main(argv: list[str]) -> int:
    args = list(argv)
    root = Path(".")
    if args and not args[0].startswith("--"):
        root = Path(args.pop(0))
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    command = args[0]
    if command not in COMMANDS:
        print(f"unknown command {command}", file=sys.stderr)
        return 2
    team = load(root)
    if team is not None and not team.declared:
        print(f"{TEAM_FILE}: needs one line, alone, 'Team mode: on' or 'Team mode: off'; "
              f"{'; '.join(team.errors) or 'none found'}", file=sys.stderr)
        return 1
    if team is None or team.declared != "on":
        why = "is absent" if team is None else "says 'Team mode: off'"
        print(f"One-person mode: {TEAM_FILE} {why}. Nothing checked.")
        return 0
    errors = validate(team)
    if errors:
        for error in errors:
            print(f"{TEAM_FILE}: {error}", file=sys.stderr)
        return 1
    if command == "--claims":
        try:
            source = Path(args[args.index("--claims") + 1])
            number = int(args[args.index("--pr") + 1])
        except (ValueError, IndexError):
            print("--claims needs FILE and --pr N", file=sys.stderr)
            return 2
        claim_errors = check_claims(json.loads(source.read_text(encoding="utf-8")), number)
        for error in claim_errors:
            print(f"Claims: {error}", file=sys.stderr)
        return 1 if claim_errors else 0
    if command == "--codeowners":
        sys.stdout.write(codeowners(team))
    elif command == "--write":
        (root / CODEOWNERS).parent.mkdir(parents=True, exist_ok=True)
        (root / CODEOWNERS).write_text(codeowners(team), encoding="utf-8")
        print(f"Wrote {CODEOWNERS}.")
    elif command == "--deciders":
        if len(args) < 2:
            print("--deciders needs a base, for example origin/main", file=sys.stderr)
            return 2
        changed = subprocess.run(["git", "diff", "--name-only", f"{args[1]}...HEAD"], cwd=root,
                                 capture_output=True, text=True, check=True).stdout.split()
        for owners, files in deciders(team, changed).items():
            print(f"One of {', '.join(owners)} approves: {', '.join(files)}")
    elif command == "--check":
        path = root / CODEOWNERS
        problems = owner_errors(root, team)
        if not path.exists() or path.read_text(encoding="utf-8") != codeowners(team):
            problems.append(f"{CODEOWNERS} does not match {TEAM_FILE}: run python3 scripts/ci/team.py --write")
        for problem in problems:
            print(problem, file=sys.stderr)
        if problems:
            return 1
        print(f"Team mode: {len(team.logins)} people; {TEAM_FILE} and {CODEOWNERS} agree.")
    elif command == "--waiting":
        for login, owners in sorted(waiting(team).items()):
            print(f"{login}: {', '.join(sorted(owners)) or '(no role)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
