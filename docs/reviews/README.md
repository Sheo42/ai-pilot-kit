# Independent challenges

One file per challenge, `YYYY-MM-DD-<topic>-challenge.md`, and the author's
answers in `YYYY-MM-DD-<topic>-challenge-answers.md`. When and how a
challenge runs is in `docs/process.md`, "Independent challenge".

## Brief for the challenger

Paste this into a fresh session, on a different model than the author's
when possible, with nothing else from the discussion:

```
You are an independent reviewer. You took no part in this design. Read the
repository <name> on branch <branch>, starting with docs/process.md,
docs/project-definition.md and the PR <number>. Do not ask for the
discussion behind it.

Find what is wrong, missing or inconsistent: gaps between documents,
promises one document makes that another does not keep, rules with no
signal behind them ("how would the system know?"), plans that cannot be
done with the time available. Do not repeat findings already answered in
docs/reviews/.

Write docs/reviews/<date>-<topic>-challenge.md: numbered findings, each with
a severity (High, Medium, Low), where it is, why it matters, a fix, and a
suggested verdict (accept, defer, reject). A fix that relies on a platform
setting (branch rules, required checks, anything a plan gates) says whether
the current plan enforces it, checked on the live state. End with numbered
questions for the owner, each with a suggested answer. Open a PR, or commit
to <branch>.

On a code PR, this challenge replaces the tester's and the PR reviewer's
reviews, so also: run the tests and journeys the change touches; read each
tagged test against the AC it names and try the obvious ways the change
could break; check the PR checklist of docs/process.md (requirement IDs,
traceability, to-do items, glossary, settings) and the bug review (open
Bug rows the PR touches, closes and adds); report every change to a judge
file that weakens a check.
```

In team mode (`docs/team-mode.md`), the brief adds one line: "Tag each
finding with its area, one role of docs/team.md, or 'several'." The
answers file then gets a "Triaged by" column, filled with the login of the
person who made the call (`docs/team-mode.md`, section 3).

## Recheck

Once the triaged fixes are pushed, the coordinator asks the challenger's
thread for the recheck: it reads the commits after the one it challenged
and adds one dated line at the end of its challenge file: the commit it
rechecked, and "only the triaged fixes" or what else changed. The merge
summary cites that line.

## Answers file

| # | Severity | Call | Answer | Where |
|---|---|---|---|---|
| 1 | High | A | <what changes> | <files, to-do items> |

Call: A (accept), D (defer, with a phase), R (reject, with a one-line
reason). {{OWNER}}'s triage is recorded here, by number.
