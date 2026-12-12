# Answers: blind challenge of team mode

Answers to `2026-12-12-team-mode-challenge.md` (commit `267b957`). The
owner triaged on 2026-12-12, in the project thread, by number: "1. yes"
(the findings no other question covers, as suggested), "2. yes", "3. the BA
can approve reqs", "4. yes" to "9. yes", and "yes" to the last question.
Applied in the commit after the challenge.

| # | Severity | Call | Answer | Where |
|---|---|---|---|---|
| 1 | High | A | The catch-all line names the product owner and the product-owner row's second approver; a test checks every line names two people | `scripts/ci/team.py`, `lines()`; `test_team.py` |
| 2 | High | A, variant (b) | The owner's call: the business analyst owner approves requirements (the product owner when the role is `agent`); the table of section 3 says so. `team.py --deciders BASE` prints who may approve each group of changed files, and the steward runs it before merging | `docs/team-mode.md`, section 3; `team.py` |
| 3 | High | A wording, D identity | No plan enforces "sessions never approve, mark ready or merge" (section 9 table); the person marks ready themselves, and every agent's team-mode line says a session never approves, marks ready or merges. Own identity for sessions: TODO-023 | `docs/team-mode.md`, sections 4 and 9; `.claude/agents/` |
| 4 | Medium | A | The team file says `Team mode: on` or `off`; `--check` fails "on" with fewer than two people or a parse error; a login cell with unbackticked text, `agent` as a login, and two rows for one role or duty are refused; logins compare without case; agents and `CLAUDE.md` point to `team.py --check` for the mode | `team.py`; `docs/team-mode.md`, sections 1 and 2 |
| 5 | Medium | A, D second part | Several ranges per person, in one cell or several rows, all checked for overlap. Author slice check: TODO-024 | `team.py`; TODO-024 |
| 6 | Medium | A | The run that sees a double claim fails, whichever pull request is older; `claims` is a required check in the reviews ruleset | `team.py`, `check_claims()`; `docs/team-mode.md`, section 9 |
| 7 | Medium | A | A pull request with no claim and no exempt marker fails; the claim line is read in any letter case, after a list mark or in bold; the cross-reference is fixed; merge batches are no longer exempt (they are off) | `team.py`; `docs/team-mode.md`, section 4 |
| 8 | Medium | A | The owner's call: people review after ready, while the full run goes; a push dismisses approvals and the thread asks again; whether merging `main` keeps them is read live (TODO-022) | `docs/team-mode.md`, sections 4 and 9 |
| 9 | Medium | A | Two rulesets: reviews and checks with no bypass, and who merges, with the steward and deputy as the only bypass; the row is "read live"; a ruleset change is announced on "Standing rulings" | `docs/team-mode.md`, section 9; TODO-022 |
| 10 | Medium | A | Every watch reads the state of `main`, the merge-order issue and new "Standing rulings" comments at each pass | `docs/team-mode.md`, section 7, item 4 |
| 11 | Medium | A | `--team` moves to bootstrap step 1; step 7 is turning team mode on when the second person joins | `docs/method/bootstrap.md` |
| 12 | Medium | A | A `shared` row (`docs/todo/`, `docs/glossary.md`, `docs/reviews/`, `docs/chronicle/journal/`) any one person may approve | template, `docs/team-mode.md`, section 2; `team.py` |
| 13 | Low | A | The deputy takes all the steward's duties on the steward's word or after two working days; an unclaimed red `main` goes to the steward or the deputy standing in | `docs/team-mode.md`, sections 3 and 7 |
| 14 | Low | A column, D workflow | The backfill CSV has a `person` column only when a record names a person; the `team` job stays, now stops before calling the code host when the file says off, and the changelog says it runs | `usage.py`; `team.yml`; `CHANGELOG.md` |
| 15 | Low | A | In team mode `--check` refuses an open to-do row whose Owner is not a role of the team file; `--owner` takes any login the file names (an empty block for one who owns no role) | `team.py`, `owner_errors()`; `todo_view.py` |
| 16 | Low | A 1, 2, 3, 5, 6; D 4 | Duplicate rows refused; the deputy is said to be required; underscores allowed in logins; unbackticked path text refused; people are invited before the team pull request. Nested paths: TODO-025 | `team.py`; `docs/team-mode.md`, sections 2 and 10 |
| 17 | Low | A | Project instructions give the login only; a session reads its roles with `team.py --waiting` and stops and asks when the login is not in the file | `docs/team-mode.md`, section 5 |
| 18 | Low | D | TODO-026 | — |
| 19 | Low | A | The merge summary is the reviewers' reading before they approve; minutes go in each approving review and the steward lists them in the merge comment | `docs/team-mode.md`, section 4, item 7 |
| 20 | Low | A | Glossary rows for decider and area, ruleset, the merge-order and "Standing rulings" issues; "Deputy steward" moved | `docs/glossary.md` |
