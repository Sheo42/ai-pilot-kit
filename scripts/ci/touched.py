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

The PR author pastes the output into the PR description; the PR reviewer
draws it again on the commit it reviews, below the merge summary. CI writes
it to the run summary (scripts/ci/check-docs.sh). With --check, only the
table is checked: a part named twice, a part with no path, a "Uses" naming
no part.

Usage: python3 scripts/ci/touched.py [repository root] [--base REF | --files FILE | --check]
  --base REF   changed files from `git diff REF...HEAD` (default: origin/main)
  --files FILE changed files, one per line; "-" reads them from the standard input
  --check      check the table only
Exit code 0, 1 when --check finds an error or git fails, 2 on a usage error.
Standard library only.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from links import Diagram, drawn, label

PARTS_FILE = Path("docs") / "architecture" / "parts.md"
HEADER = ("Part", "Paths", "Uses")
NONE = {"", "—", "-", "none"}
MAX_PARTS = 30
FILES_SHOWN = 20  # per part, in the folded list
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
        row = dict(zip(columns, cells))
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
    for part in parts:
        if part.name in seen:
            errors.append(f"{PARTS_FILE}:{part.line}: part {part.name} is named twice")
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
        return "\n".join(lines + [f"No parts yet: the architect lists them in `{PARTS_FILE}`.", ""])
    by_part, orphans = group(parts, files)
    if not by_part and not orphans:
        return "\n".join(lines + ["No file changed.", ""])
    names = [f"{part.name} ({count(len(by_part[part.name]))})" for part in parts if part.name in by_part]
    summary = "Touched: " + (", ".join(names) if names else "no part")
    if orphans:
        summary += f"; in no part: {count(len(orphans))}"
    lines += [summary + ".", "", LEGEND, "", *drawn(diagram(parts, by_part, orphans)), ""]
    lines += ["<details><summary>Changed files by part</summary>", ""]
    for name, paths in [(p.name, by_part[p.name]) for p in parts if p.name in by_part] + [("In no part", orphans)]:
        if not paths:
            continue
        shown = ", ".join(f"`{path}`" for path in paths[:FILES_SHOWN])
        more = f" and {len(paths) - FILES_SHOWN} more" if len(paths) > FILES_SHOWN else ""
        lines.append(f"- **{name}**: {shown}{more}")
    return "\n".join(lines + ["", "</details>", ""])


def changed_files(root: Path, base: str) -> list[str]:
    """Files changed since the branch left `base`; a renamed file counts at both paths."""
    result = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git diff {base}...HEAD failed")
    return [line for line in result.stdout.splitlines() if line]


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
    check = "--check" in args
    if check:
        args.remove("--check")
    if len(args) > 1 or (check and options) or len(options) > 1:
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
    sys.stdout.write(render(parts, files))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
