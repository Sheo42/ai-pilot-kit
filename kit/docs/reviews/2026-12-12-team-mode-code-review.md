# Code review: team mode

Automated code review at medium effort, run as its own agent on
`origin/main...HEAD` at commit `20fd354`, before the blind challenge. Every
finding was applied in the next commit, with a test.

| # | Severity | Where | Finding | Answer |
|---|---|---|---|---|
| 1 | Important | `scripts/ci/todo_view.py`, team view | Rows written in one-person mode name the owner ("Dana"), not `product-owner`, and a cell may name several roles: both missed every "Waiting on" block | Fixed: the owner's name counts as `product-owner`; cells are split on commas; `docs/team-mode.md`, section 8, says so |
| 2 | Important | `scripts/kit/init.py` | `--team` looked for its template after changing files, so a missing template left a half-made copy that a rerun refuses | Fixed: the template is read before any change |
| 3 | Important | `scripts/ci/usage.py`, backfill | `person` was lost through the backfill CSV | Fixed: a `person` column, read as empty from an older file |
| 4 | Important | `scripts/ci/team.py`, `validate` | Two person-owned roles naming the same path gave two CODEOWNERS lines, the last silently winning | Fixed: refused, naming both roles |
| 5 | Nit | `team.py`, `CLAIMS` | `\s*` let an empty `Claims:` line take IDs from the next line | Fixed: spaces and tabs only |
| 6 | Nit | `todo_view.py`, `--owner` | In team mode an unknown login printed an empty block | Fixed: exit 2 naming the login; the docs say `--owner` keeps one "Waiting on" block |
| 7 | Nit | `team.py`, `main` | An unknown command passed in one-person mode | Fixed: commands are checked first, in both modes |
| 8 | Nit | `docs/glossary.md` | Two new rows out of alphabetical order | Fixed: moved |
