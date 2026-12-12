# Code review: `usage.py events`, agent lines from the session's events

`/code-review` at medium effort, 2026-12-12, on the working tree of branch `claude/project-thread-s5yq7t` (from
`main`), before its first commit. Nine findings: all fixed.

| # | Severity | Finding | Answer |
|---|---|---|---|
| 1 | Important | The agent table added typed totals and events input sides together, though they measure different things | Fixed: `AgentRecord.source` (`hand` or `events`), two columns, "Tokens (k)" and "Input side (k)", never added up; test `test_events_lines_and_typed_lines_are_never_added_up` |
| 2 | Important | A page that is JSON but not a `list_events` answer (an error answer) gave no events, silently | Fixed: refused, naming the file; test `test_events_name_the_file_of_a_wrong_page` |
| 3 | Important | A reply without `message.id` was dropped | Fixed: keyed by the event's `uuid` or `id`, else counted on its own; test `test_events_read_the_flat_shape_count_replies_without_ids_and_name_odd_agents` |
| 4 | Important | Only the `{"assistant": {...}}` event shape was read | Fixed: the flat shape `{"type": "assistant", "message": ...}` too; same test |
| 5 | Nit | A usage value that is not a number, or a missing file, gave a raw traceback | Fixed: refused, naming the file; test `test_events_name_the_file_of_a_wrong_page` |
| 6 | Nit | Replies with no `parent_tool_use_id` beside ones with it were not counted as a call | Fixed: they count as one more call; flat-shape test |
| 7 | Nit | Agent names the record does not allow were all folded into `other` | Fixed: each character not allowed becomes `-`; flat-shape test |
| 8 | Nit | `list_events` and the events measure were not in the glossary | Fixed: "Usage record" says both ways |
| 9 | Nit | The chronicler was not told the two figures are not comparable | Fixed: separate columns, one way per agent in an entry |
