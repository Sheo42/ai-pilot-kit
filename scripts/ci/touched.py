#!/usr/bin/env python3
"""Draw which parts of the architecture a pull request touches, as a Mermaid diagram.

The parts come from the table of docs/architecture/parts.md, kept by the
architect: each part, the paths that belong to it (globs), and the parts it
uses. The changed files come from git. Each changed file belongs to the part
whose matching path is the most specific (the longest pattern), so
`docs/architecture/**` wins over `docs/**`.

The diagram draws every part and its "Uses" links; a touched part is orange,
marked ✎, with its number of changed files; an untouched part is grey; the
changed files of no part are one red box (✘), so a new folder the table
does not know yet is seen. Above the diagram, one plain line names the
touched parts, for a screen that does not draw Mermaid; below it, the
files of each part, folded.

Past MAX_PARTS parts, only the touched parts and their direct neighbours are
drawn, so a big system still fits a phone screen.

CI draws it, so no session spends tokens on it: on each push to a pull
request, .github/workflows/touched.yml runs this script with --update-pr,
which writes the diagram into the pull request description between two
markers (START and END), in place of the one there, or at the end the
first time. The rest of the description is left as it is; a session that
rewrites the description keeps the markers and what is between them. A
person can still run the script by hand to see the diagram before pushing.
CI checks the table (scripts/ci/check-docs.sh). With
--check, only the table is checked: a part named twice, a part with no
path, a "Uses" naming no part.

Usage: python3 scripts/ci/touched.py [repository root] [--base REF | --files FILE | --check] [--update-pr]
  --base REF   changed files from `git diff REF...HEAD` (default: origin/main)
  --files FILE changed files, one per line; "-" reads them from the standard input
  --check      check the table only
  --update-pr  write the diagram into the pull request description, from a
               GitHub Actions job (GITHUB_TOKEN, GITHUB_REPOSITORY,
               GITHUB_EVENT_PATH, GITHUB_API_URL) instead of printing it
Exit code 0, 1 when --check finds an error, git fails or the update fails,
2 on a usage error. Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from links import Diagram, drawn, label, node_id

PARTS_FILE = Path("docs") / "architecture" / "parts.md"
HEADER = ("Part", "Paths", "Uses")
NONE = {"", "—", "-", "none"}
MAX_PARTS = 30
FILES_SHOWN = 20  # per part, in the folded list
START = "<!-- architecture-touched: start. Written by CI (scripts/ci/touched.py) on each push; keep these markers -->"
END = "<!-- architecture-touched: end -->"
TOO_BIG_HINT = f"fewer parts or fewer arrows in `{PARTS_FILE.as_posix()}`"
CLASSES = [
    "classDef touched fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#000",
    "classDef other fill:#eceff1,stroke:#90a4ae,color:#555",
    "classDef missing fill:#ffcdd2,stroke:#c62828,color:#000",
]
LEGEND = (
    "Orange (✎): parts this pull request changes, with their number of files; grey: parts it does not touch; "
    "red (✘): changed files no part claims (`docs/architecture/parts.md`). Arrows: a part uses another."
)


@dataclass
class Part:
    name: str
    line: int
    paths: list[str]
    uses: list[str]
    patterns: list[tuple[str, re.Pattern[str]]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.patterns = [(path, glob_regex(path)) for path in self.paths]


def glob_regex(pattern: str) -> re.Pattern[str]:
    """A path glob: `*` and `?` stay inside one folder, `**` crosses folders,
    a trailing `/` means everything below."""
    if pattern.endswith("/"):
        pattern += "**"
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out)


def split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def read_parts(root: Path) -> tuple[list[Part], list[str]]:
    """The parts of the table and the errors found in it; no file, no parts."""
    path = root / PARTS_FILE
    if not path.exists():
        return [], []
    parts: list[Part] = []
    errors: list[str] = []
    columns: list[str] | None = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.lstrip().startswith("|"):
            if columns is not None:
                break  # the end of the parts table
            continue
        cells = split_row(line)
        if columns is None:
            if tuple(cells[:3]) == HEADER:
                columns = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue  # the separator row
        row = dict(zip(columns, cells, strict=False))  # a short row leaves its last cells empty
        name = row.get("Part", "")
        paths = re.findall(r"`([^`]+)`", row.get("Paths", ""))
        uses = [use.strip() for use in row.get("Uses", "").split(",") if use.strip() not in NONE]
        where = f"{PARTS_FILE}:{number}"
        if not name:
            errors.append(f"{where}: a row with no part name")
            continue
        if not paths:
            errors.append(f"{where}: part {name} has no path (write each path in backticks)")
        parts.append(Part(name, number, paths, uses))
    if columns is None:
        errors.append(f"{PARTS_FILE}: no table with the columns {', '.join(HEADER)}")
    seen: set[str] = set()
    boxes: dict[str, str] = {}  # the diagram's node ID -> the first part with it
    for part in parts:
        if part.name in seen:
            errors.append(f"{PARTS_FILE}:{part.line}: part {part.name} is named twice")
        elif (first := boxes.setdefault(node_id(part.name), part.name)) != part.name:
            # Two names that differ only in punctuation would be drawn as one box.
            errors.append(f"{PARTS_FILE}:{part.line}: part {part.name} would be drawn in the box of {first}")
        seen.add(part.name)
    for part in parts:
        for use in part.uses:
            if use not in seen:
                errors.append(f"{PARTS_FILE}:{part.line}: part {part.name} uses {use}, which is no part")
            elif use == part.name:
                errors.append(f"{PARTS_FILE}:{part.line}: part {part.name} uses itself")
    return parts, errors


def owner(parts: list[Part], path: str) -> Part | None:
    """The part of a file: the one whose matching pattern is the longest; the first on a tie."""
    best: tuple[int, Part] | None = None
    for part in parts:
        for text, regex in part.patterns:
            if regex.fullmatch(path) and (best is None or len(text) > best[0]):
                best = (len(text), part)
    return best[1] if best else None


def group(parts: list[Part], files: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    by_part: dict[str, list[str]] = {}
    orphans: list[str] = []
    for path in sorted(set(files)):
        part = owner(parts, path)
        if part is None:
            orphans.append(path)
        else:
            by_part.setdefault(part.name, []).append(path)
    return by_part, orphans


def count(n: int) -> str:
    return f"{n} file" if n == 1 else f"{n} files"


def diagram(parts: list[Part], by_part: dict[str, list[str]], orphans: list[str]) -> Diagram:
    shown = {part.name for part in parts}
    if len(parts) > MAX_PARTS:
        shown = set(by_part)
        for part in parts:
            if part.name in by_part:
                shown.update(part.uses)
            elif any(use in by_part for use in part.uses):
                shown.add(part.name)
    picture = Diagram(CLASSES, direction="TB")  # top to bottom: a phone screen is narrow
    idents: dict[str, str] = {}
    for part in parts:
        if part.name not in shown:
            continue
        files = by_part.get(part.name)
        text = label(f"✎ {part.name} · {count(len(files))}") if files else label(part.name)
        idents[part.name] = picture.node(f"part {part.name}", text, "touched" if files else "other", signed=False)
    for part in parts:
        for use in part.uses:
            if part.name in idents and use in idents and use != part.name:
                picture.edge(idents[part.name], "-->", idents[use])
    if orphans:
        picture.node("no part", f"✘ In no part · {count(len(orphans))}", "missing", signed=False)
    return picture


def render(parts: list[Part], files: list[str]) -> str:
    lines = ["## Architecture touched", ""]
    if not parts:
        return "\n".join([*lines, f"No parts yet: the architect lists them in `{PARTS_FILE}`.", ""])
    by_part, orphans = group(parts, files)
    if not by_part and not orphans:
        return "\n".join([*lines, "No file changed.", ""])
    names = [f"{part.name} ({count(len(by_part[part.name]))})" for part in parts if part.name in by_part]
    summary = "Touched: " + (", ".join(names) if names else "no part")
    if orphans:
        summary += f"; in no part: {count(len(orphans))}"
    lines += [summary + ".", "", LEGEND, "", *drawn(diagram(parts, by_part, orphans), TOO_BIG_HINT), ""]
    lines += ["<details><summary>Changed files by part</summary>", ""]
    for name, paths in [(p.name, by_part[p.name]) for p in parts if p.name in by_part] + [("In no part", orphans)]:
        if not paths:
            continue
        shown = ", ".join(f"`{path}`" for path in paths[:FILES_SHOWN])
        more = f" and {len(paths) - FILES_SHOWN} more" if len(paths) > FILES_SHOWN else ""
        lines.append(f"- **{name}**: {shown}{more}")
    return "\n".join([*lines, "", "</details>", ""])


def changed_files(root: Path, base: str) -> list[str]:
    """Files changed since the branch left `base`; a renamed file counts at both paths."""
    result = subprocess.run(  # noqa: S603 - fixed arguments, the base is a git revision
        ["git", "-C", str(root), "diff", "--name-only", "--no-renames", f"{base}...HEAD"],  # noqa: S607 - git from PATH
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git diff {base}...HEAD failed")
    return [line for line in result.stdout.splitlines() if line]


def splice(body: str, section: str) -> str:
    """The description with the section between the markers: replaced when there is
    exactly one START with one END after it, added at the end the first time. Markers
    left broken by an edit (one missing, out of order, twice) are removed, never what
    lies between them, and the section is added at the end: no text written by hand
    is lost and the description does not grow at each push."""
    block = f"{START}\n{section.rstrip()}\n{END}"
    start = body.find(START)
    end = body.find(END, start + len(START)) if start != -1 else -1
    if end != -1 and body.count(START) == 1 and body.count(END) == 1:
        return body[:start] + block + body[end + len(END) :]
    body = body.replace(START, "").replace(END, "")
    return f"{body.rstrip()}\n\n{block}\n" if body.strip() else f"{block}\n"


def update_pr(section: str, env: dict[str, str] = os.environ) -> None:  # type: ignore[assignment]
    """Write the section into the description of the pull request of this Actions run."""
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    number = event["pull_request"]["number"]
    url = f"{env.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{env['GITHUB_REPOSITORY']}/pulls/{number}"
    if not url.startswith("https://"):
        raise ValueError(f"GITHUB_API_URL must use https, not {url!r}")  # the token goes nowhere else
    headers = {
        "Authorization": f"Bearer {env['GITHUB_TOKEN']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    read = urllib.request.Request(url, headers=headers)  # noqa: S310 - https only, checked above
    # Known limit: an edit saved between this read and the write below is lost; the window
    # is one round trip, and the job runs again on the next push.
    with urllib.request.urlopen(read, timeout=30) as response:  # noqa: S310
        body = json.load(response).get("body") or ""  # read just before writing: the latest text
    new = splice(body, section)
    if new == body:
        return
    data = json.dumps({"body": new}).encode()
    write = urllib.request.Request(  # noqa: S310 - https only, checked above
        url, data=data, method="PATCH", headers={**headers, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(write, timeout=30):  # noqa: S310
        pass


def main(argv: list[str]) -> int:
    args = list(argv)
    options: dict[str, str] = {}
    for flag in ("--base", "--files"):
        if flag in args:
            index = args.index(flag)
            if index + 1 >= len(args):
                print(f"{flag} needs a value", file=sys.stderr)
                return 2
            options[flag] = args[index + 1]
            del args[index : index + 2]
    check, update = "--check" in args, "--update-pr" in args
    for flag in ("--check", "--update-pr"):
        if flag in args:
            args.remove(flag)
    if len(args) > 1 or (check and (options or update)) or len(options) > 1:
        print(__doc__.split("Usage:")[1].split("Exit")[0].rstrip(), file=sys.stderr)
        return 2
    root = Path(args[0]) if args else Path(".")
    parts, errors = read_parts(root)
    if check:
        for error in errors:
            print(error, file=sys.stderr)
        return 1 if errors else 0
    if "--files" in options:
        source = options["--files"]
        text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
        files = [line.strip() for line in text.splitlines() if line.strip()]
    else:
        try:
            files = changed_files(root, options.get("--base", "origin/main"))
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 1
    for error in errors:
        print(f"warning: {error}", file=sys.stderr)
    section = render(parts, files)
    if not update:
        sys.stdout.write(section)
        return 0
    try:
        update_pr(section)
    except (KeyError, OSError, ValueError) as error:  # urllib's HTTPError is an OSError
        print(f"could not update the pull request description: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
