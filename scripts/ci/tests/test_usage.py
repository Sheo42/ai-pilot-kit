"""Tests of scripts/ci/usage.py: time and tokens per agent role."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import usage


def test_free_text_line_with_two_models() -> None:
    line = (
        " claude-opus-5-5: 55.4 M tokens read from cache, 567 k written to cache, 165 k output, "
        "8,660 uncached input; claude-haiku-5-5 (tool helpers): 26 k read from cache, 29 k written, 6 k output."
    )
    found = usage.parse_free_text(line)
    assert found["claude-opus-5-5"] == {"read": 55_400_000, "written": 567_000, "output": 165_000, "input": 8_660}
    assert found["claude-haiku-5-5"] == {"read": 26_000, "written": 29_000, "output": 6_000, "input": 0}


def test_free_text_line_without_figures_gives_nothing() -> None:
    assert usage.parse_free_text(" claude-fable-5-2: figures not available in this container.") == {}


@pytest.mark.parametrize(
    ("entry", "model", "role"),
    [
        ("2026-12-06-merge-order-challenge", "claude-fable-5-2", "challenger"),
        ("2026-11-20-sign-in-build", "claude-opus-5-5", "builder"),
        ("2026-11-23-data-model-design", "claude-opus-5-5", "design"),
        ("2026-11-24-issue-watch", "claude-opus-5-5", "watch"),
        ("2026-11-21-anything", "claude-fable-5-2", "challenger"),
    ],
)
def test_role_guess(entry: str, model: str, role: str) -> None:
    assert usage.guess_role(entry, model) == role


def _journal(tmp_path: Path, entries: dict[str, str]) -> Path:
    journal = tmp_path / "journal"
    journal.mkdir()
    for name, text in entries.items():
        (journal / f"{name}.md").write_text(text, encoding="utf-8")
    return journal


def test_backfill_then_report_prefers_an_entry_s_own_records(tmp_path: Path) -> None:
    journal = _journal(
        tmp_path,
        {
            "2026-11-20-build": "**Usage.** claude-opus-5-5: 10 M read from cache, 100 k written, 20 k output.\n",
            "2026-11-21-no-figures-challenge": "# y\n\n**Usage.** not available.\n",
        },
    )
    backfill = tmp_path / "usage-backfill.csv"
    assert usage.write_backfill(usage.backfill_records(journal), backfill) == 2
    # Later, the first entry gets its own record: the backfill row is no longer counted.
    own = "<!-- usage: role=fix model=claude-opus-5-5 read=1 written=2 output=3 input=4 active_min=5 source=session -->"
    (journal / "2026-11-20-build.md").write_text(f"# x\n\n**Usage.** measured.\n{own}\n", encoding="utf-8")
    assert usage.main(["report", "--journal", str(journal), "--backfill", str(backfill)]) == 0
    records = [r for r in usage.read_backfill(backfill) if r.entry not in {"2026-11-20-build"}]
    records += list(usage.entry_records(journal))
    text = usage.report(records)
    assert "| fix | 1 |" in text and "0.1 (1 timed)" in text
    assert "1 journal entries with figures, 1 without" in text


def test_record_comment_round_trip(tmp_path: Path) -> None:
    record = usage.Record(
        "2026-12-07",
        "2026-12-07-x",
        "builder",
        "claude-opus-5-5",
        {"read": 9, "written": 8, "output": 7, "input": 6},
        42,
        "session",
    )
    journal = _journal(tmp_path, {"2026-12-07-x": f"**Usage.** y\n{record.comment()}\n"})
    assert list(usage.entry_records(journal)) == [record]


def test_turns_add_running_totals_across_a_restart(tmp_path: Path) -> None:
    # Running totals as `result` events give them: 3 turns, then the process restarts, then 1 turn.
    rows = [
        ("2026-12-07T06:07:12Z", 1460, 1281, 53_738, 103),
        ("2026-12-07T06:07:21Z", 992, 2137, 140_193, 169),
        ("2026-12-07T06:15:27Z", 8940, 8710, 227_438, 847),
        ("2026-12-07T09:00:00Z", 60_000, 500, 1_000, 10),
    ]
    path = tmp_path / "turns.csv"
    lines = ["at,model,duration_ms,api_ms,input,written,read,output"]
    lines += [f"{at},claude-opus-5-5,{d},{api},0,0,{read},{out}" for at, d, api, read, out in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tokens, turn_s, model_s = usage.sum_turns(path)
    assert tokens["claude-opus-5-5"]["read"] == 227_438 + 1_000
    assert tokens["claude-opus-5-5"]["output"] == 847 + 10
    assert turn_s == pytest.approx((1460 + 992 + 8940 + 60_000) / 1000)
    assert model_s == pytest.approx((8710 + 500) / 1000)


def test_measure_counts_each_reply_once_and_caps_idle_gaps(tmp_path: Path) -> None:
    events = [
        {
            "uuid": "1",
            "timestamp": "2026-12-07T06:00:00Z",
            "message": {"id": "a", "model": "m", "usage": {"output_tokens": 5}},
        },
        {
            "uuid": "2",
            "timestamp": "2026-12-07T06:01:00Z",
            "message": {"id": "a", "model": "m", "usage": {"output_tokens": 5}},
        },
        {
            "uuid": "3",
            "timestamp": "2026-12-07T07:01:00Z",
            "message": {"id": "b", "model": "m", "usage": {"cache_read_input_tokens": 7}},
        },
    ]
    path = tmp_path / "t.jsonl"
    path.write_text("\n".join(json.dumps(e) for e in events) + "\nnot json\n", encoding="utf-8")
    tokens, active = usage.measure_transcripts([str(path)], idle_cap_s=300)
    assert tokens["m"] == {"read": 7, "written": 0, "output": 5, "input": 0}
    assert active == 60 + 300


def test_measure_without_transcripts_says_so(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert usage.main(["measure", "--role", "builder", "--transcripts", str(tmp_path / "*.jsonl")]) == 1
    assert "not available" in capsys.readouterr().err


def test_measure_counts_a_subagent_s_parallel_time_once(tmp_path: Path) -> None:
    main = [{"uuid": "m1", "timestamp": "2026-12-07T06:00:00Z"}, {"uuid": "m2", "timestamp": "2026-12-07T06:04:00Z"}]
    sub = [{"uuid": "s1", "timestamp": "2026-12-07T06:01:00Z"}, {"uuid": "s2", "timestamp": "2026-12-07T06:03:00Z"}]
    # A resumed session copies the main session's events into a new file.
    files = []
    for name, events in (("main", main), ("sub", sub), ("resumed", main)):
        path = tmp_path / f"{name}.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
        files.append(str(path))
    _, active = usage.measure_transcripts(files, idle_cap_s=300)
    assert active == 240


def _turns(tmp_path: Path, rows: list[str]) -> Path:
    path = tmp_path / "turns.csv"
    path.write_text(
        "at,model,duration_ms,api_ms,input,written,read,output\n" + "\n".join(rows) + "\n", encoding="utf-8"
    )
    return path


def test_turns_see_a_restart_in_one_column_for_every_column(tmp_path: Path) -> None:
    # After the restart the model time and the reads end higher than before; only the output drops.
    path = _turns(
        tmp_path,
        [
            "2026-12-07T06:00:00Z,claude-opus-5-5,10,1000,0,0,50000,100",
            "2026-12-07T09:00:00Z,claude-opus-5-5,10,1500,0,0,60000,90",
        ],
    )
    tokens, _, model_s = usage.sum_turns(path)
    assert tokens["claude-opus-5-5"]["read"] == 110_000
    assert tokens["claude-opus-5-5"]["output"] == 190
    assert model_s == pytest.approx(2.5)


def test_turns_order_by_time_not_by_text(tmp_path: Path) -> None:
    path = _turns(
        tmp_path,
        [
            "2026-12-07T06:07:12.500Z,m,0,20,0,0,150,0",
            "2026-12-07T06:07:12Z,m,0,10,0,0,100,0",
        ],
    )
    tokens, _, _ = usage.sum_turns(path)
    assert tokens["m"]["read"] == 150


def test_report_reads_a_late_entry_without_records_from_its_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    journal = _journal(tmp_path, {"2026-12-10-late": "**Usage.** claude-opus-5-5: 40 M read from cache, 1 k output.\n"})
    backfill = tmp_path / "usage-backfill.csv"
    usage.write_backfill([], backfill)
    assert usage.main(["report", "--journal", str(journal), "--backfill", str(backfill)]) == 0
    assert "| builder | 1 | 40.0 M |" in capsys.readouterr().out


def test_a_record_that_is_not_a_whole_number_names_its_entry(tmp_path: Path) -> None:
    bad = "<!-- usage: role=builder model=m read=0.9M source=session -->"
    journal = _journal(tmp_path, {"2026-12-10-bad": f"**Usage.** x\n{bad}\n"})
    with pytest.raises(SystemExit, match=r"2026-12-10-bad\.md"):
        list(usage.entry_records(journal))


def test_an_unknown_role_is_counted_as_other_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    odd = "<!-- usage: role=developer model=m read=5 written=0 output=1 input=0 source=session -->"
    journal = _journal(tmp_path, {"2026-12-10-port": f"**Usage.** x\n{odd}\n"})
    (record,) = usage.entry_records(journal)
    assert record.role == "other"
    assert "'developer'" in capsys.readouterr().err


def test_agent_records_round_trip_and_their_table(tmp_path: Path) -> None:
    calls = [
        usage.AgentRecord("2026-12-11", "2026-12-11-x", "builder", "tester", 34_626, 1, 3, 2, 1),
        usage.AgentRecord("2026-12-11", "2026-12-11-x", "builder", "pr-reviewer", 2_000_000, 2, None),
    ]
    text = "**Usage.** y\n" + "\n".join(c.comment() for c in calls) + "\n"
    journal = _journal(tmp_path, {"2026-12-11-x": text})
    assert list(usage.agent_records(journal)) == calls
    table = usage.agent_table(calls, ["architect", "tester"])
    first = table.index("| pr-reviewer | 2 | 1 | 2,000 k | — | not measured | — | — |")
    assert first < table.index("| tester | 1 | 1 | 35 k | — | 0 (1 timed) | 2 | 1 |")
    assert "| architect | 0 | 0 | 0 k | — | — | — | — |" in table


@pytest.mark.parametrize(
    "line",
    [
        "<!-- agent-usage: role=builder tokens=5 -->",
        "<!-- agent-usage: role=builder agent=tester tokens=-5 -->",
        "<!-- agent-usage: role=builder agent=tester tokens=5 calls=0 -->",
        "<!-- agent-usage: role=builder agent=tester tokens=0.5M -->",
        "<!-- agent-usage: role=builder agent=tester tokens=5 findings=-1 -->",
        "<!-- agent-usage: role=builder agent=tester -->",
    ],
)
def test_a_malformed_agent_record_is_skipped_with_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], line: str
) -> None:
    good = "<!-- agent-usage: role=builder agent=feature-dev:code_reviewer tokens=5 -->"
    journal = _journal(tmp_path, {"2026-12-11-y": f"{line}\n{good}\n"})
    assert [a.agent for a in usage.agent_records(journal)] == ["feature-dev:code_reviewer"]
    assert "skipped" in capsys.readouterr().err


def test_report_counts_entries_without_agent_lines(tmp_path: Path) -> None:
    own = "<!-- usage: role=builder model=m read=1 written=0 output=1 input=0 source=session -->"
    journal = _journal(tmp_path, {"2026-12-01-a": own, "2026-12-02-b": own})
    text = usage.report(list(usage.entry_records(journal)), [], names=["tester"])
    assert "2 entries with records of their own have no agent line" in text and "| tester | 0 |" in text


def test_report_refuses_a_month_that_does_not_exist() -> None:
    with pytest.raises(SystemExit):
        usage.main(["report", "--month", "2026-13"])


def test_agent_command_prints_the_record(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["agent", "--role", "builder", "--agent", "tester", "--tokens", "34626", "--seconds", "3"]
    assert usage.main([*args, "--findings", "2", "--blocking", "0"]) == 0
    assert capsys.readouterr().out.strip() == (
        "<!-- agent-usage: role=builder agent=tester tokens=34626 calls=1 seconds=3 findings=2 blocking=0 -->"
    )


def test_report_for_one_month(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    own = "<!-- usage: role=builder model=m read=7000000 written=0 output=1 input=0 source=session -->"
    call = "<!-- agent-usage: role=builder agent=tester tokens=10 -->"
    journal = _journal(
        tmp_path,
        {"2026-11-30-old": f"**Usage.** x\n{own}\n", "2026-12-02-new": f"**Usage.** x\n{own}\n{call}\n"},
    )
    backfill = tmp_path / "usage-backfill.csv"
    usage.write_backfill([], backfill)
    assert usage.main(["report", "--journal", str(journal), "--backfill", str(backfill), "--month", "2026-12"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Month 2026-12.")
    assert "| builder | 1 | 7.0 M |" in out and "| tester | 1 | 1 |" in out


def test_blocking_counts_without_findings() -> None:
    calls = [
        usage.AgentRecord("2026-12-11", "e", "builder", "pr-reviewer", 1, findings=3),
        usage.AgentRecord("2026-12-11", "f", "builder", "pr-reviewer", 1, blocking=1),
    ]
    assert "| 3 | 1 |" in usage.agent_table(calls)


def test_report_names_records_with_an_unknown_role(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    odd = "<!-- usage: role=buider model=m read=5 written=0 output=1 input=0 source=session -->"
    journal = _journal(tmp_path, {"2026-12-10-typo": f"**Usage.** x\n{odd}\n"})
    backfill = tmp_path / "usage-backfill.csv"
    usage.write_backfill([], backfill)
    assert usage.main(["report", "--journal", str(journal), "--backfill", str(backfill)]) == 0
    assert "2026-12-10-typo.md (buider)" in capsys.readouterr().out


def _assistant(mid: str, agent: str | None, read: int, parent: str | None = None, written: int = 0) -> dict:
    inner: dict = {
        "message": {
            "id": mid,
            "model": "claude-opus-5-5",
            "usage": {
                "cache_read_input_tokens": read,
                "cache_creation_input_tokens": written,
                "input_tokens": 1,
                "output_tokens": 8,
            },
        }
    }
    if agent:
        inner["subagent_type"] = agent
    if parent:
        inner["parent_tool_use_id"] = parent
    return {"created_at": "2026-12-11T08:00:00Z", "assistant": {"internal_anthropic_catchall": inner}}


def test_events_count_each_subagent_reply_once_and_leave_the_thread_out(tmp_path: Path) -> None:
    # A reply comes as one event per content block, all with the same usage: counted once.
    events = [
        _assistant("m1", None, 100),
        _assistant("t1", "tester", 30, "call-a", written=5),
        _assistant("t1", "tester", 30, "call-a", written=5),
        _assistant("t2", "tester", 10, "call-b"),
        _assistant("r1", "pr-reviewer", 7),
    ]
    saved = tmp_path / "page1.json"  # as the tool saves a large answer: a list of text blocks
    saved.write_text(json.dumps([{"type": "text", "text": json.dumps({"ccr": {"data": events[:3]}})}]), "utf-8")
    raw = tmp_path / "page2.json"
    raw.write_text(json.dumps({"ccr": {"data": events[3:]}}), "utf-8")
    totals = usage.sum_agent_events([saved, raw])
    assert totals == {"tester": (30 + 5 + 1 + 10 + 1, 2), "pr-reviewer": (8, 1)}


def test_events_prints_agent_lines_that_read_back(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = tmp_path / "p.json"
    page.write_text(json.dumps({"ccr": {"data": [_assistant("a", "tester", 5, "c")]}}), "utf-8")
    assert usage.main(["events", "--role", "builder", "--review", "tester=3/1", str(page)]) == 0
    line = capsys.readouterr().out.strip()
    assert line == (
        "<!-- agent-usage: role=builder agent=tester tokens=6 calls=1 findings=3 blocking=1 source=events -->"
    )
    journal = tmp_path / "journal"
    journal.mkdir()
    (journal / "2026-12-11-x.md").write_text(f"**Usage.** y\n{line}\n", "utf-8")
    (record,) = usage.agent_records(journal)
    assert (record.agent, record.tokens, record.findings, record.blocking) == ("tester", 6, 3, 1)


@pytest.mark.parametrize("review", ["tester=1/2", "developer=1/0", "tester"])
def test_events_refuses_a_review_that_does_not_add_up(tmp_path: Path, review: str) -> None:
    page = tmp_path / "p.json"
    page.write_text(json.dumps({"ccr": {"data": [_assistant("a", "tester", 5)]}}), "utf-8")
    with pytest.raises(SystemExit):
        usage.main(["events", "--role", "builder", "--review", review, str(page)])


def test_events_without_a_subagent_says_so(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    page = tmp_path / "p.json"
    page.write_text(json.dumps({"ccr": {"data": [_assistant("m", None, 5)]}}), "utf-8")
    assert usage.main(["events", "--role", "builder", str(page)]) == 1
    assert "No subagent reply" in capsys.readouterr().err


@pytest.mark.parametrize("content", ["not json", "[]", '{"ccr": {"data": 3}}'])
def test_a_page_that_is_not_a_list_events_answer_names_its_file(tmp_path: Path, content: str) -> None:
    page = tmp_path / "bad.json"
    page.write_text(content, "utf-8")
    with pytest.raises(SystemExit, match="bad.json"):
        usage.sum_agent_events([page])


def test_events_lines_and_typed_lines_are_never_added_up(tmp_path: Path) -> None:
    # Code review of the events port: a typed total and an events input side are different measures.
    typed = "<!-- agent-usage: role=builder agent=tester tokens=34626 calls=1 -->"
    events = "<!-- agent-usage: role=builder agent=tester tokens=2400000 calls=2 source=events -->"
    journal = tmp_path / "journal"
    journal.mkdir()
    (journal / "2026-12-11-a.md").write_text(f"x\n{typed}\n", "utf-8")
    (journal / "2026-12-12-b.md").write_text(f"x\n{events}\n", "utf-8")
    records = list(usage.agent_records(journal))
    assert [r.source for r in records] == ["hand", "events"]
    assert records[1].comment() == events
    assert "| tester | 3 | 2 | 35 k | 2,400 k |" in usage.agent_table(records)


def test_events_read_the_flat_shape_count_replies_without_ids_and_name_odd_agents(tmp_path: Path) -> None:
    flat = [
        {"type": "assistant", "uuid": "u1", "subagent_type": "team.reviewer", "message": {"usage": {"input_tokens": 4}}},
        {"type": "assistant", "uuid": "u2", "subagent_type": "tester", "parent_tool_use_id": "c1",
         "message": {"usage": {"input_tokens": 2}}},
        {"type": "assistant", "uuid": "u3", "subagent_type": "tester", "message": {"usage": {"input_tokens": 3}}},
    ]
    page = tmp_path / "p.json"
    page.write_text(json.dumps({"data": flat}), "utf-8")
    assert usage.sum_agent_events([page]) == {"team-reviewer": (4, 1), "tester": (5, 2)}


@pytest.mark.parametrize("content", ['{"error": "rate limited"}', '{"ccr": {"data": [{"assistant": {"subagent_type": "t", '
                                     '"message": {"id": "a", "usage": {"input_tokens": "n/a"}}}}]}}'])
def test_events_name_the_file_of_a_wrong_page(tmp_path: Path, content: str) -> None:
    page = tmp_path / "wrong.json"
    page.write_text(content, "utf-8")
    with pytest.raises(SystemExit, match="wrong.json"):
        usage.sum_agent_events([page])
    with pytest.raises(SystemExit, match="missing.json"):
        usage.sum_agent_events([tmp_path / "missing.json"])
