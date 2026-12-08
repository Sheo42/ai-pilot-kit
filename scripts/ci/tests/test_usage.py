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
