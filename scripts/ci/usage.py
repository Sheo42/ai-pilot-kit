#!/usr/bin/env python3
"""Time and tokens used by each agent role, across the project.

The rules are in `.claude/agents/chronicler.md`, "Usage line and usage record".

Every journal entry carries, besides its readable "**Usage.**" line, one
machine-readable record per model, as an HTML comment:

    <!-- usage: role=builder model=claude-opus-5-5 read=30100000 written=401000
         output=108000 input=245 active_min=95 source=session -->

(on one line). Under it, one record per agent the thread called as a subagent,
with the total its tool result gave (Claude Code ends an agent call's result
with its token total, tool uses and duration):

    <!-- agent-usage: role=builder agent=tester tokens=34626 calls=1 seconds=3 findings=2 blocking=0 -->

(`findings` and `blocking`: what a reviewing agent found, so its value can be
counted as well as its cost; left out for an agent that does not review.)

`events` writes these agent lines from the session itself instead of by
hand: from saved pages of its `assistant` events (`list_events`), each model
reply counted once, per subagent type. Its tokens are the input side only
(read from cache, written to cache, fresh input): an event carries the usage
its reply started with, before its output was written. Its lines end with
`source=events` so a reader can tell them from hand-written totals.

These tokens are already inside the thread's own record (assumption,
2026-12-11: a session's `result` totals include its subagents), so the agent
table shows which agents a thread delegated to and what they cost, not extra
spend. Work a thread does itself is not split out: the table measures
delegation, not every use of a role.

Older entries, written before the record existed, are read once
into `docs/chronicle/usage-backfill.csv` (`backfill`), which is then frozen;
a project with no such entries has no backfill file.
`report` adds both up per role, per model, per month and per agent;
`--month YYYY-MM` keeps one month.

Subcommands:
  measure   count this container's Claude Code transcripts (tokens and active
            time) and print the record lines for a role
  turns     add up a CSV of a session's `result` events (columns at, model,
            duration_ms, api_ms, input, written, read, output; see `sum_turns`)
            and print the record lines
  backfill  read the journal's free-text usage lines into the backfill CSV
  agent     print the record line of one agent call (or of several calls added up)
  events    print the agent record lines of a session, from saved pages of its
            `assistant` events (`list_events` answers; see `sum_agent_events`)
  report    totals per role, per model, per month and per agent, in Markdown

Active time is the time the agent was working: the sum of its turns'
durations (`turns`), or the sum of the gaps between consecutive transcript
messages, each gap capped at the idle cap (`measure`, default 5 minutes).
"""

from __future__ import annotations

import argparse
import collections
import csv
import glob
import itertools
import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JOURNAL = ROOT / "docs" / "chronicle" / "journal"
BACKFILL = ROOT / "docs" / "chronicle" / "usage-backfill.csv"

ROLES = ("builder", "challenger", "design", "fix", "watch", "coordinator", "chronicler", "other")
SOURCES = ("session", "transcript", "journal", "none")
TOKEN_KEYS = ("read", "written", "output", "input")
FIELDS = ("date", "entry", "role", "model", *TOKEN_KEYS, "active_min", "source", "person")

RECORD_RE = re.compile(r"<!--\s*usage:\s*(?P<body>[^>]*?)\s*-->")
AGENT_RE = re.compile(r"<!--\s*agent-usage:\s*(?P<body>[^>]*?)\s*-->")
AGENT_NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_:-]*")
UNKNOWN_ROLES: list[str] = []  # "entry: role" of each record counted as `other`
AGENTS_DIR = ROOT / ".claude" / "agents"
MONTH_RE = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
MODEL_RE = re.compile(r"claude-(?:opus|fable|sonnet|haiku)-\d+-\d+|Opus 5\.5|Fable 5\.2|\bFable\b")
MODEL_NAMES = {"Opus 5.5": "claude-opus-5-5", "Fable 5.2": "claude-fable-5-2", "Fable": "claude-fable-5-2"}
NUMBER = r"(\d+(?:[.,]\d+)?)\s*(M|k|K)?"
PATTERNS = {
    "read": re.compile(NUMBER + r"\s*(?:tokens\s+)?read\b"),
    "written": re.compile(NUMBER + r"\s*(?:tokens\s+)?written(?: to cache)?"),
    "output": re.compile(NUMBER + r"\s*(?:tokens\s+)?output"),
    "input": re.compile(NUMBER + r"\s*uncached input"),
}


@dataclass
class Record:
    """Tokens and active time of one role on one model, for one journal entry."""

    date: str
    entry: str
    role: str
    model: str
    tokens: dict[str, int] = field(default_factory=lambda: dict.fromkeys(TOKEN_KEYS, 0))
    active_min: int | None = None
    source: str = "none"
    person: str = ""  # the login whose project ran it, in team mode (docs/team-mode.md, section 8)

    def row(self) -> dict[str, str]:
        return {
            "date": self.date,
            "entry": self.entry,
            "role": self.role,
            "model": self.model,
            **{k: str(self.tokens[k]) for k in TOKEN_KEYS},
            "active_min": "" if self.active_min is None else str(self.active_min),
            "source": self.source,
            "person": self.person,
        }

    def comment(self) -> str:
        parts = [f"role={self.role}", f"model={self.model}"]
        parts += [f"{k}={self.tokens[k]}" for k in TOKEN_KEYS]
        if self.active_min is not None:
            parts.append(f"active_min={self.active_min}")
        parts.append(f"source={self.source}")
        if self.person:
            parts.append(f"person={self.person}")
        return "<!-- usage: " + " ".join(parts) + " -->"


@dataclass
class AgentRecord:
    """Tokens of the calls of one agent, run as a subagent, in one journal entry."""

    date: str
    entry: str
    role: str
    agent: str
    tokens: int
    calls: int = 1
    seconds: int | None = None
    findings: int | None = None
    blocking: int | None = None
    source: str = "hand"  # `events`: input-side tokens from the session's events, not the call's total

    def comment(self) -> str:
        parts = [f"role={self.role}", f"agent={self.agent}", f"tokens={self.tokens}", f"calls={self.calls}"]
        for key in ("seconds", "findings", "blocking"):
            value = getattr(self, key)
            if value is not None:
                parts.append(f"{key}={value}")
        if self.source != "hand":
            parts.append(f"source={self.source}")
        return "<!-- agent-usage: " + " ".join(parts) + " -->"


def _scaled(value: str, unit: str | None) -> int:
    whole, _, part = value.partition(",")
    # "8,660" is a thousands separator; "0,9" a decimal comma.
    number = float(whole + part) if len(part) == 3 and not unit else float(value.replace(",", "."))
    scale = {"M": 1_000_000, "k": 1_000, "K": 1_000}.get(unit or "", 1)
    return round(number * scale)


def parse_free_text(text: str) -> dict[str, dict[str, int]]:
    """Token counts per model in a free-text usage line; empty when it gives none."""
    found: dict[str, dict[str, int]] = {}
    marks = list(MODEL_RE.finditer(text))
    segments: list[tuple[str, str]]
    if marks:
        segments = []
        for i, mark in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            segments.append((MODEL_NAMES.get(mark.group(0), mark.group(0)), text[mark.end() : end]))
    else:
        segments = [("unknown", text)]
    for model, segment in segments:
        counts = {}
        for key, pattern in PATTERNS.items():
            match = pattern.search(segment)
            counts[key] = _scaled(match.group(1), match.group(2)) if match else 0
        if counts["read"] or counts["output"]:
            total = found.setdefault(model, dict.fromkeys(TOKEN_KEYS, 0))
            for key in TOKEN_KEYS:
                total[key] += counts[key]
    return found


def guess_role(entry: str, model: str) -> str:
    """The role of a journal entry written before records existed, from its name and model."""
    name = entry.lower()
    if "challenge" in name or "recheck" in name or model.startswith("claude-fable"):
        return "challenger"
    if "watch" in name:
        return "watch"
    if "design" in name or "adr" in name:
        return "design"
    if name.split("-", 3)[-1].startswith(("fix", "repair")):
        return "fix"
    return "builder"


def usage_line(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("**Usage.**"):
            return line[len("**Usage.**") :]
    return None


def backfill_records(journal: Path) -> Iterator[Record]:
    """One record per model of each entry's free-text usage line; `none` when it has no figures."""
    for path in sorted(journal.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if RECORD_RE.search(text):
            continue  # the entry has its own records
        line = usage_line(text)
        if line is None:
            continue
        date, entry = path.name[:10], path.stem
        counts = parse_free_text(line)
        if not counts:
            yield Record(date, entry, guess_role(entry, ""), "unknown", source="none")
            continue
        for model, tokens in counts.items():
            yield Record(date, entry, guess_role(entry, model), model, tokens, source="journal")


def entry_records(journal: Path) -> Iterator[Record]:
    """The records written in the entries themselves."""
    for path in sorted(journal.glob("*.md")):
        for match in RECORD_RE.finditer(path.read_text(encoding="utf-8")):
            values = dict(pair.split("=", 1) for pair in match.group("body").split() if "=" in pair)
            try:
                tokens = {k: int(values.get(k, "0")) for k in TOKEN_KEYS}
                active = values.get("active_min")
                minutes = int(active) if active else None
            except ValueError as error:
                raise SystemExit(
                    f"{path.name}: usage record with a value that is not a whole number: {error}"
                ) from None
            role, source = values.get("role", "other"), values.get("source", "none")
            if source not in SOURCES:
                raise SystemExit(f"{path.name}: usage record source '{source}' is not a known one")
            role = _known_role(path.name, role)
            yield Record(path.name[:10], path.stem, role, values.get("model", "unknown"), tokens, minutes, source,
                         values.get("person", ""))


def _known_role(name: str, role: str) -> str:
    """A role the report knows; an unknown one is counted as `other`, with a warning, never a crash."""
    if role in ROLES:
        return role
    print(f"{name}: usage record role '{role}' is not one of {', '.join(ROLES)}; counted as 'other'", file=sys.stderr)
    UNKNOWN_ROLES.append(f"{name} ({role})")
    return "other"


def agent_records(journal: Path) -> Iterator[AgentRecord]:
    """The agent records written in the entries."""
    for path in sorted(journal.glob("*.md")):
        for match in AGENT_RE.finditer(path.read_text(encoding="utf-8")):
            values = dict(pair.split("=", 1) for pair in match.group("body").split() if "=" in pair)
            agent = values.get("agent", "")
            try:
                tokens, calls = int(values.get("tokens", "-1")), int(values.get("calls", "1"))
                seconds, findings, blocking = (
                    int(values[k]) if values.get(k) else None for k in ("seconds", "findings", "blocking")
                )
            except ValueError:
                tokens, calls, seconds, findings, blocking = -1, 0, None, None, None
            negative = any((v or 0) < 0 for v in (seconds, findings, blocking))
            if not AGENT_NAME_RE.fullmatch(agent) or tokens < 0 or calls < 1 or negative:
                print(f"{path.name}: agent record skipped, it needs agent=NAME, tokens >= 0, calls >= 1: "
                      f"{match.group(0)}", file=sys.stderr)
                continue
            role = _known_role(path.name, values.get("role", "other"))
            source = "events" if values.get("source") == "events" else "hand"
            yield AgentRecord(
                path.name[:10], path.stem, role, agent, tokens, calls, seconds, findings, blocking, source
            )


def _pages(path: Path) -> Iterator[dict[str, object]]:
    """The events of one saved `list_events` answer: the tool's text blocks, or its JSON itself."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        texts = [b["text"] for b in data if isinstance(b, dict) and "text" in b] if isinstance(data, list) else []
        if isinstance(data, list) and not texts:
            raise SystemExit(f"{path}: not a list_events answer (no text block)")
        pages = [json.loads(t) for t in texts] if texts else [data]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SystemExit(f"{path}: not a list_events answer: {error}") from None
    for page in pages:
        body = page.get("ccr", page) if isinstance(page, dict) else None
        events = body.get("data") if isinstance(body, dict) else None
        if not isinstance(events, list):
            raise SystemExit(f"{path}: not a list_events answer (no data list)")
        yield from (e for e in events if isinstance(e, dict))


def _agent_name(raw: str) -> str:
    """A subagent type as a record name: each character the name does not allow becomes `-`."""
    name = re.sub(r"[^A-Za-z0-9_:-]", "-", raw.strip())
    return name if AGENT_NAME_RE.fullmatch(name) else f"agent-{name}"


def sum_agent_events(paths: Iterable[Path]) -> dict[str, tuple[int, int]]:
    """(input-side tokens, calls) per subagent type, from saved pages of a session's `assistant` events.

    Each model reply is counted once (a reply comes as one event per content block, each with the
    same `usage`, under `message.id`). The thread's own replies (no `subagent_type`) are left out:
    the agent table measures delegation. An event is `{"assistant": {...}}` (the reply possibly
    under `internal_anthropic_catchall`) or flat, `{"type": "assistant", "message": ...}`. A reply
    without `message.id` is keyed by the event's own `uuid` or `id`, and counted, never dropped.
    Calls are the distinct `parent_tool_use_id` values of an agent's replies, plus one for its
    replies that carry none.
    """
    seen: set[str] = set()
    tokens: dict[str, int] = collections.defaultdict(int)
    parents: dict[str, set[str]] = collections.defaultdict(set)
    orphans: set[str] = set()
    keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    for path in paths:
        for event in _pages(path):
            body = event.get("assistant")
            if isinstance(body, dict):
                inner = body.get("internal_anthropic_catchall", body)
            else:
                inner = event if event.get("type") == "assistant" else None
            if not isinstance(inner, dict) or not inner.get("subagent_type"):
                continue
            message = inner.get("message")
            if not isinstance(message, dict) or not isinstance(message.get("usage"), dict):
                continue
            key = str(message.get("id") or event.get("uuid") or event.get("id") or f"#{len(seen)}")
            if key in seen:
                continue
            seen.add(key)
            agent = _agent_name(str(inner["subagent_type"]))
            try:
                tokens[agent] += sum(int(message["usage"].get(k) or 0) for k in keys)
            except (TypeError, ValueError) as error:
                raise SystemExit(f"{path}: a reply's usage is not a whole number: {error}") from None
            parent = inner.get("parent_tool_use_id") or event.get("parent_tool_use_id")
            if parent:
                parents[agent].add(str(parent))
            else:
                orphans.add(agent)
    return {agent: (total, len(parents[agent]) + (agent in orphans)) for agent, total in tokens.items()}


def read_backfill(path: Path) -> Iterator[Record]:
    if not path.exists():
        return
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            tokens = {k: int(row[k] or 0) for k in TOKEN_KEYS}
            active = row["active_min"]
            yield Record(
                row["date"],
                row["entry"],
                row["role"],
                row["model"],
                tokens,
                int(active) if active else None,
                row["source"],
                row.get("person") or "",  # a backfill written before team mode has no such column
            )


def write_backfill(records: Iterable[Record], path: Path) -> int:
    rows = [r.row() for r in records]
    fields = FIELDS if any(row["person"] for row in rows) else FIELDS[:-1]  # a person column only in team mode
    for row in rows:
        if "person" not in fields:
            del row["person"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def _parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def measure_transcripts(files: Iterable[str], idle_cap_s: float) -> tuple[dict[str, dict[str, int]], float]:
    """Tokens per model (each reply once) and active seconds, from Claude Code transcripts."""
    seen: set[str] = set()
    tokens: dict[str, dict[str, int]] = {}
    stamps: dict[str, datetime] = {}
    keys = {
        "input_tokens": "input",
        "cache_creation_input_tokens": "written",
        "cache_read_input_tokens": "read",
        "output_tokens": "output",
    }
    for name in files:
        with open(name, encoding="utf-8") as handle:
            for line in handle:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                message = event.get("message") or {}
                stamp = _parse_time(str(event.get("timestamp") or ""))
                key = str(event.get("uuid") or message.get("id") or "")
                if stamp and key:  # a resumed session copies earlier events: count each once
                    stamps[key] = stamp
                usage, mid = message.get("usage"), message.get("id")
                if not usage or not mid or mid in seen:
                    continue
                seen.add(mid)
                total = tokens.setdefault(message.get("model", "unknown"), dict.fromkeys(TOKEN_KEYS, 0))
                for raw, key in keys.items():
                    total[key] += int(usage.get(raw) or 0)
    # One timeline for the main session and its subagents, so parallel work is not counted twice.
    times = sorted(stamps.values())
    active = sum(min((b - a).total_seconds(), idle_cap_s) for a, b in itertools.pairwise(times))
    return tokens, active


def sum_turns(path: Path) -> tuple[dict[str, dict[str, int]], float, float]:
    """Tokens per model, turn seconds and model seconds, from a CSV of a session's `result` events.

    Columns: at, model, duration_ms, api_ms, input, written, read, output, copied from each
    `result` event: `duration_ms` is that turn's own time; `duration_api_ms` (api_ms) and the
    `modelUsage` counts are running totals since the session's process started, so they drop
    back when the process restarts (a container restart). An event where any running total is
    lower than at the previous event starts a new run, for every column at once; the total is
    the sum of each run's last values. One row per model per event, in any order.
    """
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    events: dict[datetime, list[dict[str, str]]] = collections.defaultdict(list)
    for number, row in enumerate(rows, start=2):
        stamp = _parse_time(row["at"])
        if stamp is None:
            raise SystemExit(f"{path}:{number}: '{row['at']}' is not a time (ISO 8601)")
        events[stamp].append(row)
    turn_ms = 0
    model_ms = 0
    tokens: dict[str, dict[str, int]] = {}
    run_api = 0
    run_tokens: dict[str, dict[str, int]] = {}

    def close_run() -> None:
        for model, counts in run_tokens.items():
            total = tokens.setdefault(model, dict.fromkeys(TOKEN_KEYS, 0))
            for key in TOKEN_KEYS:
                total[key] += counts[key]

    for stamp in sorted(events):
        group = events[stamp]
        turn_ms += max(int(r["duration_ms"] or 0) for r in group)
        api = max(int(r["api_ms"] or 0) for r in group)
        now = {r["model"]: {k: int(r[k] or 0) for k in TOKEN_KEYS} for r in group}
        restarted = api < run_api or any(
            now[m][k] < run_tokens[m][k] for m in now if m in run_tokens for k in TOKEN_KEYS
        )
        if restarted:
            close_run()
            model_ms += run_api
            run_tokens = {}
        run_api = api
        run_tokens.update(now)
    close_run()
    model_ms += run_api
    return tokens, turn_ms / 1000, model_ms / 1000


def runs_total(values: list[int]) -> int:
    """Sum of the last value of each run of rising running totals (a drop marks a restart)."""
    total, last = 0, 0
    for value in values:
        if value < last:
            total += last
        last = value
    return total + last


def records_for(
    tokens: dict[str, dict[str, int]], active_s: float, role: str, source: str, entry: str = ""
) -> list[Record]:
    """One record per model; the active time goes on the model that wrote the most output."""
    if not tokens:
        return []
    main = max(tokens, key=lambda m: tokens[m]["output"])
    date = entry[:10]
    return [
        Record(date, entry, role, model, counts, round(active_s / 60) if model == main else None, source)
        for model, counts in sorted(tokens.items())
    ]


def _millions(value: int) -> str:
    return f"{value / 1_000_000:.1f} M"


def known_agents(directory: Path = AGENTS_DIR) -> list[str]:
    """The agents the project defines, so one never called shows with 0."""
    return sorted(p.stem for p in directory.glob("*.md"))


def report(
    records: list[Record],
    agents: Iterable[AgentRecord] = (),
    month: str = "",
    names: Iterable[str] = (),
    unknown: Iterable[str] = (),
) -> str:
    """Markdown tables: per role, per model, per month, per agent; one month only when `month` is given."""
    agents = list(agents)
    if month:
        records = [r for r in records if r.date.startswith(month)]
        agents = [a for a in agents if a.date.startswith(month)]
    lines = [f"Month {month}.", ""] if month else []
    measured = [r for r in records if r.source != "none"]
    unmeasured = {r.entry for r in records if r.source == "none"} - {r.entry for r in measured}
    lines.append(
        f"{len({r.entry for r in measured})} journal entries with figures, {len(unmeasured)} without. "
        "Totals are lower bounds: entries without figures, journal entries without a usage line and "
        "threads that wrote no entry are not counted. A line that counted a whole container may "
        "include earlier work of the same thread, also counted by an earlier entry."
    )
    keys: dict[str, Callable[[Record], str]] = {
        "Role": lambda r: r.role,
        "Model": lambda r: r.model,
        "Month": lambda r: r.date[:7],
    }
    if any(r.person for r in measured):  # team mode: records name the person whose project ran them
        keys["Person"] = lambda r: r.person or "not named"
    for title, key in keys.items():
        groups: dict[str, list[Record]] = collections.defaultdict(list)
        for record in measured:
            groups[key(record)].append(record)
        lines += [
            "",
            f"| {title} | Entries | Read from cache | Written to cache | Output | Active time (h) |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name in sorted(groups, key=lambda g: -sum(r.tokens["read"] for r in groups[g])):
            group = groups[name]
            timed = [r.active_min for r in group if r.active_min is not None]
            hours = f"{sum(timed) / 60:.1f} ({len(timed)} timed)" if timed else "not measured"
            lines.append(
                f"| {name} | {len({r.entry for r in group})} | {_millions(sum(r.tokens['read'] for r in group))} "
                f"| {_millions(sum(r.tokens['written'] for r in group))} "
                f"| {_millions(sum(r.tokens['output'] for r in group))} | {hours} |"
            )
    # Only entries with records of their own can have agent lines; backfilled ones cannot.
    own = {r.entry for r in measured if r.source in ("session", "transcript")}
    silent = sorted(own - {a.entry for a in agents})
    lines += ["", agent_table(agents, names)]
    lines += [
        "",
        f"{len(silent)} entries with records of their own have no agent line: they called no agent, "
        "or did not record the calls.",
    ]
    unknown = list(unknown)
    if unknown:
        lines += ["", f"Counted as `other`, with a role the report does not know: {', '.join(unknown)}."]
    return "\n".join(lines)


def _thousands(value: int) -> str:
    return f"{value / 1_000:,.0f} k"


def _kind_total(group: list[AgentRecord], source: str) -> str:
    """The tokens of one kind of line in a group, "—" when it has none of that kind."""
    kind = [a.tokens for a in group if a.source == source]
    if not group and source == "hand":
        return _thousands(0)  # an agent never called shows 0
    return _thousands(sum(kind)) if kind else "—"


def agent_table(agents: list[AgentRecord], names: Iterable[str] = ()) -> str:
    """Calls and tokens per agent run as a subagent; each known agent shows, with 0 when never called."""
    groups: dict[str, list[AgentRecord]] = collections.defaultdict(list)
    for name in names:
        groups[name] = []
    for record in agents:
        groups[record.agent].append(record)
    if not groups:
        return "No agent records: no thread recorded the agents it called."
    lines = [
        "Agents called as subagents: this measures delegation. Their tokens are already in the "
        "tables above; work a thread does itself (often the developer's) is not split out.",
        "",
        "Tokens (k) are the calls' own totals, typed from each call's result; input side (k) comes from "
        "the session's events (`usage.py events`), without output. The two are not comparable, so they "
        "are never added up.",
        "",
        "| Agent | Calls | Entries | Tokens (k) | Input side (k) | Time (min) | Findings | Blocking |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in sorted(groups, key=lambda g: (-sum(a.tokens for a in groups[g]), g)):
        group = groups[name]
        timed = [a.seconds for a in group if a.seconds is not None]
        if not group:
            minutes = "—"
        elif timed:
            minutes = f"{sum(timed) / 60:.0f} ({len(timed)} timed)"
        else:
            minutes = "not measured"
        found = [a.findings for a in group if a.findings is not None]
        blocked = [a.blocking for a in group if a.blocking is not None]
        findings = str(sum(found)) if found else "—"
        blocking = str(sum(blocked)) if blocked else "—"
        lines.append(
            f"| {name} | {sum(a.calls for a in group)} | {len({a.entry for a in group})} "
            f"| {_kind_total(group, 'hand')} | {_kind_total(group, 'events')} | {minutes} | {findings} | {blocking} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("measure", "turns"):
        command = sub.add_parser(name)
        command.add_argument("--role", required=True, choices=ROLES)
        command.add_argument("--entry", default="", help="journal entry name, YYYY-MM-DD-title")
        if name == "turns":
            command.add_argument("csv", type=Path)
        else:
            command.add_argument(
                "--transcripts", default=os.path.expanduser("~/.claude/projects/**/*.jsonl"), help="glob"
            )
            command.add_argument("--idle-cap-min", type=float, default=float(os.environ.get("USAGE_IDLE_CAP_MIN", 5)))
    one = sub.add_parser("agent")
    one.add_argument("--role", required=True, choices=ROLES)
    one.add_argument("--agent", required=True)
    one.add_argument("--entry", default="", help="journal entry name, YYYY-MM-DD-title")
    one.add_argument("--tokens", type=int, required=True, help="the call's token total (several calls: their sum)")
    one.add_argument("--calls", type=int, default=1)
    one.add_argument("--seconds", type=int, help="the call's duration (several calls: their sum)")
    one.add_argument("--findings", type=int, help="a reviewing agent: findings it raised")
    one.add_argument("--blocking", type=int, help="a reviewing agent: findings that block the merge")
    ev = sub.add_parser("events")
    ev.add_argument("--role", required=True, choices=ROLES)
    ev.add_argument("--entry", default="", help="journal entry name, YYYY-MM-DD-title")
    ev.add_argument(
        "--review",
        action="append",
        default=[],
        metavar="AGENT=FINDINGS/BLOCKING",
        help="what a reviewing agent found, such as tester=3/0 (once per agent)",
    )
    ev.add_argument("pages", type=Path, nargs="+", help="saved list_events answers (JSON)")
    back = sub.add_parser("backfill")
    back.add_argument("--journal", type=Path, default=JOURNAL)
    back.add_argument("--out", type=Path, default=BACKFILL)
    rep = sub.add_parser("report")
    rep.add_argument("--journal", type=Path, default=JOURNAL)
    rep.add_argument("--backfill", type=Path, default=BACKFILL)
    rep.add_argument("--month", default="", help="YYYY-MM: that month only")
    rep.add_argument("--agents", type=Path, default=AGENTS_DIR, help="the agent definitions, listed with 0 when unused")
    args = parser.parse_args(argv)
    UNKNOWN_ROLES.clear()
    if getattr(args, "month", "") and not MONTH_RE.fullmatch(args.month):
        parser.error("--month: YYYY-MM, with a month from 01 to 12")

    if args.command == "agent":
        if not AGENT_NAME_RE.fullmatch(args.agent):
            parser.error("--agent: a name such as tester, code-review or Explore")
        counts = (args.seconds, args.findings, args.blocking)
        if args.tokens < 0 or args.calls < 1 or any((v or 0) < 0 for v in counts):
            parser.error("--tokens, --seconds, --findings and --blocking are 0 or more, --calls 1 or more")
        call = AgentRecord(args.entry[:10], args.entry, args.role, args.agent, args.tokens, args.calls, *counts)
        print(call.comment())
        return 0

    if args.command == "events":
        reviews: dict[str, tuple[int, int]] = {}
        for item in args.review:
            agent, _, text = item.partition("=")
            match = re.fullmatch(r"(\d+)/(\d+)", text)
            if not AGENT_NAME_RE.fullmatch(agent) or not match or int(match[2]) > int(match[1]):
                parser.error(f"--review {item}: AGENT=FINDINGS/BLOCKING, blocking at most findings")
            if agent in reviews:
                parser.error(f"--review {agent} given twice: add its reviews up into one")
            reviews[agent] = (int(match[1]), int(match[2]))
        totals = sum_agent_events(args.pages)
        if not totals:
            print("No subagent reply with usage in these pages: no agent line to write.", file=sys.stderr)
            return 1
        missing = set(reviews) - set(totals)
        if missing:
            parser.error(f"--review names agents with no reply in these pages: {', '.join(sorted(missing))}")
        for agent, (tokens, calls) in sorted(totals.items()):
            found, blocking = reviews.get(agent, (None, None))
            call = AgentRecord(
                args.entry[:10], args.entry, args.role, agent, tokens, calls, None, found, blocking, "events"
            )
            print(call.comment())
        return 0

    if args.command in ("measure", "turns"):
        if args.command == "measure":
            files = glob.glob(args.transcripts, recursive=True)
            tokens, active = measure_transcripts(files, args.idle_cap_min * 60)
            source = "transcript"
        else:
            tokens, active, model_s = sum_turns(args.csv)
            source = "session"
            print(f"Model time (API): {model_s / 60:.0f} min; turn time: {active / 60:.0f} min.", file=sys.stderr)
        records = records_for(tokens, active, args.role, source, args.entry)
        if not records:
            print("No usage found: write the usage line as not available, and say why.", file=sys.stderr)
            return 1
        for record in records:
            print(record.comment())
        return 0
    if args.command == "backfill":
        count = write_backfill(backfill_records(args.journal), args.out)
        print(f"{count} rows written to {args.out}")
        return 0
    own = list(entry_records(args.journal))
    with_records = {r.entry for r in own}
    backfilled = [r for r in read_backfill(args.backfill) if r.entry not in with_records]
    known = with_records | {r.entry for r in backfilled}
    # An entry written after the backfill with a free-text line only is read from its text.
    late = [r for r in backfill_records(args.journal) if r.entry not in known]
    records = backfilled + late + own
    agents = list(agent_records(args.journal))
    print(report(records, agents, args.month, known_agents(args.agents), UNKNOWN_ROLES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
