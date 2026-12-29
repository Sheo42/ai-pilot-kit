# Changelog

## Unreleased

1. The kit is public, under the MIT licence (`LICENSE`).
   `scripts/kit/init.py` removes the licence from a new project, whose
   owner chooses its own.
2. `docs.yml` runs on the runner labels of the repository variable
   `CI_RUNS_ON`, or on GitHub's hosted runners when it is unset; a project
   on a self-hosted runner sets the variable instead of editing the
   workflow. A new push to a pull request cancels its older run.
3. `docs/method/ci-runners.md`: hosted or self-hosted runners, never a
   self-hosted runner for a public repository, and how one machine serves
   several repositories.
4. Fix: `docs.yml` was rejected by GitHub since 0.1.0 (`hashFiles` is not
   allowed in a job's `if`), so a project's document checks never ran. The
   check moves to each step's `if`. A project that copied 0.1.0 does the
   same. The kit's CI now runs
   `actionlint` on the workflows.
5. `README.md`, "What you need, and what you do not": a new project needs
   only the copy made by "Use this template"; it does not clone the kit's
   repository and does not need the first project. `docs/method/bootstrap.md`
   and `KIT.md` say the same.

6. Link diagrams: `scripts/ci/links.py` draws, in Mermaid, each use case
   with its ACs and tests, each module's requirements with their `Related`
   requirements and ADRs, and the to-do items that block others, coloured
   by test coverage. CI puts them in the run summary; the PR reviewer
   pastes a PR's own into its merge summary. `check_docs.py` now fails on a
   `Related` or `Related ADRs` row naming something that does not exist
   (`docs/traceability.md`, "Diagrams of the links").
7. Mutation tests: `docs/mutation/README.md` says when to run them, which
   modules are critical, how to set up the tool and cut its noise, the four
   verdicts (Gap, Bug, Equivalent, Accepted) and the fresh session's sample
   check; `docs/templates/mutation-ledger.md` is the file each run fills.
   `docs/process.md`, the tester agent, the artefacts table and the
   glossary point to them.
8. Issues between projects: a project asks another, or the kit, for
   something with a `sync` issue made from `.github/ISSUE_TEMPLATE/sync.md`
   (where it comes from, what it wants, how to know it is done). The watch
   reports `sync` issues even when the owner's own account opened them, and
   the receiving thread closes the issue once it has taken it into
   account, with a comment naming the pull request or to-do item that
   carries the work (`docs/coordinator.md`, section 10, items 4 to 6). A new project creates
   the `sync` label (`docs/method/bootstrap.md`).
9. The watch of the code host: a scheduled task a few times a day that
   reads the last check time from a state file, searches what changed
   (issues, pull request comments and reviews, `sync` issues), posts one
   numbered message, and never writes to the code host
   (`docs/coordinator.md`, section 10, item 1; set up in the first week,
   `docs/method/bootstrap.md`).
10. Link diagrams at a large project's size: the to-do diagram draws only
    the open items that wait on others and what they wait on; a diagram past
    Mermaid's limits (50,000 characters or 500 links) is named with its
    sizes instead of drawn, since GitHub would show an error box; an
    `--only` ID that names no diagram fails (exit code 1), and an AC
    selects its module; labels escape `#`, `<` and `>`; a `Related ADRs`
    row may name `ADR-NNNN to come` for a reserved number, which passes
    the check and is not drawn (`docs/traceability.md`, "Diagrams of the
    links").
11. Fix: in the link diagrams, two names that differ only by `-` and `_`
    (two test files, say) shared one box; each now has its own.
12. Wording: suggested answers go on questions (and options and findings)
    only, never on plain steps or instructions (`CLAUDE.md` rule 3,
    `docs/coordinator.md` section 7, `docs/method/workflow.md`,
    `docs/method/principles.md`). The old wording, "each list item with a
    suggested answer", could be read as covering steps too.
13. Two rules from a project's move of its CI runner: warn the owner before
   restarting a CI runner, its container engine or its machine, since a
   restart cancels the running job (`docs/coordinator.md`, section 6, item
   13; `docs/method/ci-runners.md`); and a command block the owner pastes
   holds no placeholder and no secret (`docs/coordinator.md`, section 7,
   item 8). The `developer` agent has both.
14. "Stop the line" also covers a draft pull request that has waited more
    than a day for the owner's triage: its thread reminds the owner once,
    with the link, and it heads the "waiting on the owner" list
    (`docs/process.md`; `docs/coordinator.md`, section 6, item 10, and
    section 7, items 6 and 7).
15. Fix: `docs.yml` installs Node.js itself (`setup-node`), as it already
   did Python: a self-hosted runner's machine without Node.js failed the
   Markdown lint. A project adds the same step to its copy.
16. Fix: `scripts/ci/tests/test_trace.py` failed in every project that set
   its own `PHASES` in `trace.py`, as the bootstrap asks: its sample
   requirements use the kit's example phases. The tests now set the
   example list themselves. A project copies the new test file.
17. A challenge fix that relies on a platform setting (branch rules,
    required checks, anything a plan gates) is checked as enforceable on the
    current plan before it reaches a triage question or a runbook; when it
    is not, the question offers the real options (`docs/process.md`,
    "Independent challenge", item 7; the challenger's brief in
    `docs/reviews/README.md`).
18. Sync issues, hardened after a question was missed for hours: it was a
    comment on a closed `sync` issue, posted under the owner's account
    with the usual tool footer, so the receiving watch took it for its own.
    Now (`docs/coordinator.md`, section 10, items 5 to 8): every sync post
    starts with a sender tag, `[from: <project>]`, and a watch knows its
    own posts by that tag only; a new question goes in a new `sync` issue
    or a comment that reopens the old one, never only on a closed issue;
    the watch reports every `sync` issue and every new comment on one,
    open or closed, whoever posts it; questions are numbered, and the
    answering project, not the asker, drafts the suggested answers for its
    own owner to approve. The template asks for the tag. A project's watch
    task updates its search to include closed `sync` issues and their
    comments.
19. "Stop the line" says who finds a stuck pull request: the thread that
    writes the merge order, each time it changes, and the scheduled watch,
    for anything red or conflicting for more than a day. A red one merges
    `main` and runs again when `main` gained code since, and goes back to
    its thread otherwise; being first in the order never re-runs it
    (`docs/process.md`; `docs/coordinator.md`, section 6, item 10). The CI
    queue extra (kit TODO-002) gains a stuck-PR check to build.
20. CI on a self-hosted runner: a Python job installs into a venv of its
    own, never into the `setup-python` install that all jobs share, and
    every job has a time limit, `CI_TIMEOUT_MINUTES` (20 minutes when
    unset). `docs.yml` does both (`docs/method/ci-runners.md`, items 7
    and 8). A project that copied `docs.yml` does the same in each of its
    Python jobs.
21. CI settings follow the runner: a setting that depends on the machine's
    size reads `RUNNER_ENVIRONMENT` and `nproc`, with a value per kind of
    runner, and a pull request that changes one says what it does on the
    hosted runner (`docs/method/ci-runners.md`, item 9). A dependency
    update pull request still red after a rebase gets a thread the same
    day (`docs/process.md`, "Stop the line"; `docs/coordinator.md`,
    section 6, item 10).
22. Time and tokens per agent role: each journal entry adds, under its
    usage line, one usage record per model (role, tokens, active time,
    source), read from the thread's own session `result` events since cloud
    threads keep no transcripts. `scripts/ci/usage.py` adds the turns up
    (`turns`), counts transcripts when there are any (`measure`), reads
    older free-text lines once (`backfill`) and totals per role, model and
    month (`report`) (`.claude/agents/chronicler.md`; `docs/coordinator.md`,
    section 9, item 2; from the first project, kit issue #28).
23. "Architecture touched": every pull request shows, as a Mermaid
    diagram, the parts of the system it changes, in orange, with their
    number of files, and the changed files no part claims, in red. The
    architect lists the parts, their folders (globs) and what each uses in
    `docs/architecture/parts.md`, which starts with the kit's own document
    and CI parts; `scripts/ci/touched.py` draws the diagram top to bottom
    for a phone, with a plain line above it for a screen that draws no
    Mermaid (GitHub's phone app does not). A new workflow,
    `.github/workflows/touched.yml`, writes it into the pull request
    description between two markers on each push, so no session spends
    tokens on it; it is the only job allowed to change pull requests, and
    it does not run for a pull request from a fork. `docs.yml` checks the
    table. A project that copied an earlier version adds the file, its
    rows and the workflow.
24. "Architecture touched" fixes, from the first project's port (kit
    issue #31): markers broken by an edit (one missing, out of order,
    pasted twice) are removed and one block is added at the end, so text
    written by hand is never lost and the description does not grow at
    each push; two part names drawn as one box ("Front end", "Front-end")
    fail the table check; the token is sent over https only; "too big to
    draw" names the parts table, not an option `touched.py` lacks; the
    kit's own parts table must exist and have parts; `touched.yml` skips
    Dependabot pull requests, whose token is read-only. A project that
    copied item 23 takes the new `touched.py`, its tests, `links.py`'s
    `drawn()` and the workflow's `if`.
25. The base rows of `docs/architecture/parts.md` claim `KIT_VERSION`
    (Process) and `.gitignore` (CI checks), which every project has, so
    they no longer show red (from a project's answer on its sync issue). A
    project adds the two paths to its own rows.
26. Fix: `docs/process.md`, "Merge order", now keeps migrations out of a
    merge batch, as `docs/coordinator.md` (section 6, item 7) already did:
    the two lists disagreed. Found by a prompt audit of the kit's
    instruction files.
27. The merge summary (`.claude/agents/pr-reviewer.md`) and the journal
    entry (`.claude/agents/chronicler.md`) are sized as "read on a phone in
    a minute" instead of a line count (10 and about 15 lines): current
    models follow a number literally and cut useful detail to fit it.
28. Tokens per agent: under its usage records, a journal entry adds one
    `agent-usage` line per agent the thread called as a subagent, with the
    token total and duration Claude Code gives at the end of each agent
    call, and, for a reviewing agent, its findings and blocking findings
    (`usage.py agent` prints it). `usage.py report` adds a table per
    agent, listing every agent of `.claude/agents/` with 0 when unused,
    and counts the entries with no agent line. A record with an unknown
    role counts as `other` and a malformed agent line is skipped, each
    with a warning, instead of stopping the report
    (`.claude/agents/chronicler.md`, item 4). From the first project: its
    records could not say which agents run.
29. Monthly usage report: a scheduled task wakes the coordinator on the
    first working day of each month; a thread records the coordinator's
    and the watch's usage in an entry dated the month's last day and runs
    `usage.py report --month YYYY-MM`; the coordinator posts the tables to
    the owner (`docs/coordinator.md`, section 10, item 10).
30. A pull request that gets an independent challenge on a different
    model from the author's is no longer reviewed by the tester or the PR
    reviewer: the challenger's brief adds their checks
    (`docs/reviews/README.md`), its thread writes the merge summary, and a
    recheck by the challenger, one dated line in the challenge file,
    checks the later commits (`docs/coordinator.md`, section 5, items 8
    and 9). The code review, now run as its own agent, the security
    engineer and the UX walkthrough still run (`docs/process.md`,
    "Reviews, by tier"). From the first project's last 20 code pull
    requests: the challenge found all 4 blockers, the code review none,
    and the tester's and PR reviewer's reviews left no record.
31. CI fails a code pull request, once it is marked ready, that adds or
    changes no code review file `docs/reviews/YYYY-MM-DD-<topic>-code-review.md`
    (`scripts/ci/reviews.py`, run by `check-docs.sh` when `REVIEW_BASE` is
    set). `docs.yml` sets it on a pull request that is not a draft, runs
    on `ready_for_review` too, and fetches two commits. A deleted or empty
    file does not count; a pull request from Dependabot is not checked. A
    project that copied `docs.yml` takes its `on:`, `fetch-depth`, and the
    `REVIEW_BASE` and `PR_AUTHOR` lines. The kit runs the same check on its
    own pull requests, with its review files in `kit/docs/reviews/`.
32. Team mode, untried: several people share a project, each owning roles
    (`docs/team-mode.md`). It is on only when `docs/team.md` says
    `Team mode: on` and names two or more people; otherwise nothing
    changes, and every new script passes with "one-person mode". The team
    file names the product owner, a merge steward and a deputy, the owner,
    second approver and paths of each role, files any person may approve
    (`shared`), and each person's number slices; `scripts/ci/team.py`
    checks it, generates `.github/CODEOWNERS` from it and prints the
    deciders of a pull request. In team mode the decider's approving review
    approves (the merge only records it), the business analyst owner
    approves requirements, sessions never approve, mark ready or merge,
    every pull request claims its to-do items
    (`.github/workflows/team.yml`), handoffs are to-do rows owned by a
    role, merge batches are off, the deputy stands in for an absent
    steward, and the to-do view prints one "Waiting on" block per person.
    In a one-person project the `team` workflow still starts a short job on
    each pull request event and skips its check. `scripts/kit/init.py --team --owner-login LOGIN`
    writes the team file. `CLAUDE.md`, `docs/process.md`,
    `docs/coordinator.md` and every agent point to it in one sentence. The
    supported code host set-up is an organisation on a paid plan, the only
    one that enforces who merges. A project takes `docs/team-mode.md`,
    `scripts/ci/team.py`, `.github/workflows/team.yml` and the changes to
    `todo_view.py`, `usage.py` and `check-docs.sh`.
33. `usage.py events` writes the `agent-usage` lines from the session itself
    instead of by hand: from saved pages of its `assistant` events
    (`list_events`), each model reply counted once, per subagent type, with
    `--review AGENT=FINDINGS/BLOCKING` for a reviewing agent. Its tokens are
    the input side only (output is not in the events), and its lines end
    with `source=events`. From a project that measures every thread this
    way (its sync issue on the kit's stricter review rules, question 2).
34. A blind challenge stays blind in project memory too: until the
    challenger's findings are written, the author's notes on the pull
    request hold only the pull request, its branch, its state and its
    numbers, and so do the notes on an earlier review or challenge of the
    same change; the coordinator cuts the rest before it starts the challenge,
    and a challenger that was shown more says so in its record
    (`docs/process.md`, "Independent challenge", item 8;
    `docs/coordinator.md`, section 3 and section 5, item 10). From a
    project whose challenger was shown, at its start, the author's note
    with the form of the fix and its lessons, and the summary of the
    earlier challenge whose finding the pull request corrected; its owner
    chose this rule over declaring the slip in each record.

## 0.1.0 (2026-11-24)

First version in its own repository. Until then the kit lived inside its
first project.

1. Files at the paths a project uses (`CLAUDE.md`, `.claude/agents/`,
   `.claude/skills/verify/`), so "Use this template" gives a working
   repository; `scripts/kit/init.py` fills the placeholders.
2. The document checks, the to-do view and the traceability matrix ship
   with the kit (`scripts/ci/`), with their tests; the owner's name and the
   phases are settings, and a project with no requirement yet passes.
3. A document-checks workflow for GitHub's hosted runners.
4. The method documents (`docs/method/`): principles, roles, workflow,
   artefacts, bootstrap.
5. Process, "The kit": how a project keeps its copy and sends improvements
   back.
