# Code review: agent usage, monthly report, challenge replaces reviews

Kit PR #34, automated code review at medium effort, run as its own agent on
`origin/main...HEAD` at commit `36c9fb0`, after the blind challenge's triage
(the challenge is a comment on the PR). Every finding was applied in the
next commit.

| # | Severity | Where | Finding | Answer |
|---|---|---|---|---|
| 1 | Important | `docs/process.md`, tier 2; `docs/coordinator.md`, row 4 and the note under its table; `CLAUDE.md`; `pr-reviewer.md`; `docs/method/roles.md`, `workflow.md` | Some places dropped the tester and PR reviewer for any challenge, others only for a challenge on a different model | Fixed: every place says "on a different model" |
| 2 | Important | `.github/workflows/kit.yml` | The new kit check fails this PR once it is ready: no file in `kit/docs/reviews/` | Fixed: this file |
| 3 | Nit | `scripts/ci/usage.py`, `_known_role` | A misspelled role moves tokens to `other` with a warning on stderr only, which the posted tables do not show | Fixed: the report names each such record |
| 4 | Nit | `usage.py`, `agent_records` | An agent line with no `tokens=` counted as 0 | Fixed: skipped with the warning |
| 5 | Nit | `usage.py`, `agent_table` | Blocking was summed only over records with findings; time showed no count of timed calls | Fixed: each column summed on its own records; "(n timed)" |
| 6 | Nit | `usage.py`, `report` | Entries without an agent line counted backfilled entries, which can never have one | Fixed: only entries with records of their own |
| 7 | Nit | `usage.py`, `AGENT_NAME_RE` | Names with `:` or `_` (plugin agents) were refused | Fixed: allowed |
| 8 | Nit | `usage.py`, `main` | `--month` was checked after reading the journal | Fixed: checked right after the arguments |
| 9 | Nit | `docs/coordinator.md`, section 5, item 8 | "Recheck" is a new term with no glossary row (`CLAUDE.md`, rule 10) | Fixed: glossary row |
