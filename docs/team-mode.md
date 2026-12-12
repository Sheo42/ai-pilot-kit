# Team mode

How {{PROJECT}} runs when several people share the work, each owning one or
more roles (business analyst, architect, tester...). It is a layer on top of
`docs/process.md` and `docs/coordinator.md`, not a second process: what this
file does not change stays as written there.

## 1. When it applies

1. Team mode is on when `docs/team.md` exists and has the line
   `Team mode: on`. With no team file, or one that says `Team mode: off`,
   the project is in one-person mode and this file does not apply. A
   session never decides the mode by reading the file by eye: it runs
   `python3 scripts/ci/team.py --check`, which prints "One-person mode" or
   "Team mode: N people", and fails a file that says on but names fewer
   than two people or is not valid.
2. Where this file and `CLAUDE.md`, `docs/process.md`, `docs/coordinator.md`
   or an agent file differ on who decides, approves, triages or merges, this
   file wins. In those files, read "{{OWNER}}" as the person this file names
   for that decision.
3. The seven roles stay, with their agent files, in both modes. A role owned
   by a person is still prepared by its agent; a role owned by `agent` works
   exactly as in one-person mode.
4. Untried as of 2026-12-12: written from a design and two blind challenges,
   before any team used it. The first team project records what it changes
   (`docs/process.md`, "The kit").

## 2. The team file

`docs/team.md` is the one place that says who owns what.
`scripts/ci/team.py --write` generates `.github/CODEOWNERS` from it, and CI
fails when the two differ, so edit the team file, never CODEOWNERS. A change
to the team file is a change to the process: the product owner approves it.

<!-- team-template -->
```markdown
# Team

Team mode: off

Turn it on (docs/team-mode.md, section 10) once a second person is in this
file: write "Team mode: on" in the line above.
Code host plan: not read yet (docs/team-mode.md, section 9).

## People and duties

| Duty | Login |
|---|---|
| Product owner | `owner-login` |
| Merge steward | `owner-login` |
| Deputy steward | — |
| Repository settings | `owner-login` |
| CI runner keeper | `owner-login` |

## Roles

| Role | Owner | Second approver | Paths |
|---|---|---|---|
| product-owner | `owner-login` | — | `CLAUDE.md`, `.claude/`, `.github/`, `scripts/ci/`, `.markdownlint-cli2.jsonc`, `docs/process.md`, `docs/coordinator.md`, `docs/team.md`, `docs/team-mode.md`, `docs/project-definition.md` |
| business-analyst | agent | — | `docs/requirements/`, `docs/use-cases.md` |
| architect | agent | — | `docs/adr/`, `docs/architecture/`, `docs/interfaces/` |
| tester | agent | — | `docs/traceability.md` |
| developer | agent | — | — |
| security-engineer | agent | — | `docs/security/` |
| pr-reviewer | agent | — | — |
| chronicler | agent | — | `docs/chronicle/` |
| shared | everyone | — | `docs/todo/`, `docs/glossary.md`, `docs/reviews/`, `docs/chronicle/journal/` |

## Number slices

| Login | To-do | ADR | Migrations |
|---|---|---|---|
| `owner-login` | 1000-1999 | 100-199 | 100-199 |
```
<!-- /team-template -->

How to fill it:

1. **Mode.** `Team mode: on` or `Team mode: off`, alone on its line, once.
   A team file without exactly one such line fails `team.py --check`.
2. **People and duties.** One login per duty, every duty filled, the
   deputy steward included: it is another person than the merge steward.
   On a repository owned by a personal account, "Repository settings" is
   that account. Logins are written in backticks; any other text in a
   login cell is an error.
3. **Roles.** The owner is one or more logins, or `agent`. A person-owned
   role names its paths (folder patterns as in CODEOWNERS, in backticks:
   add the test and source folders once the stack is chosen) and a second
   approver, because the code host refuses an author's approval of their
   own pull request. A role owned by `agent` gets no CODEOWNERS line: its
   agent review covers it, and its files fall to the first line, `*`,
   which names the product owner and the product-owner row's second
   approver. The `shared` row names files nearly every pull request
   touches: any one person of the team may approve them, so they do not
   make the product owner a reviewer of every pull request. A path belongs
   to one row only.
4. **Number slices.** One row per person, one column per kind of number the
   project uses (to-do, ADR, migration, use case, a requirements module).
   A cell may hold several ranges, comma-separated, when a person asked for
   another. Slices never overlap; `team.py` checks it.

## 3. Who decides what

| Decision | Who | Recorded by |
|---|---|---|
| Approve a requirement | The business analyst owner; the product owner when the role is `agent` | Their approving review on the pull request |
| Change scope, accept a risk, sign off a phase gate, deploy | Product owner | Their approving review, or the to-do item for a decision outside a pull request |
| Change the process, a role, an agent, CI or the team file | Product owner | Their approving review |
| Accept an ADR | Architect owner; the product owner when the role is `agent` | Their approving review |
| Approve the rest of an area | That area's owner in the team file | Their approving review |
| Merge | The merge steward; the deputy for the steward's own pull requests, and for all of them while the steward is away | The merge |
| Triage a challenge finding | The owner of the area the challenger tagged; the product owner for a finding in two areas or none, and for every finding of a global challenge | The "Triaged by" column of the answers file |
| A round-limit decision, deleting a flaky test | The owner of the area | The to-do item |
| A new rule after a miss, keeping or dropping a lesson | Product owner | The to-do item |
| Repository settings, restarting the CI runner | The logins the team file names for them | — |

1. **Merging records, it does not approve.** In one-person mode a merge
   approves the requirements and accepts the ADRs a pull request holds. In
   team mode the decider's approving review does. Before merging, the
   steward runs `python3 scripts/ci/team.py --deciders origin/main` on the
   pull request's branch, which prints who may approve each group of
   changed files, and merges only once each group has an approval of the
   latest commit.
2. **When the area's owner is the author** (the usual case: sessions open
   pull requests under their person's login), the second approver of the
   team file approves. A CODEOWNERS line names the owner and the second
   approver together, so the code host takes either approval: that one of
   them is not the author is checked by the code host, which refuses an
   author's own approval.
3. **A ruling** names its author and its area. A ruling outside its
   author's area needs the product owner.

## 4. A pull request, start to merge

1. **Claim.** The thread opens its pull request as a draft at the start of
   the task, once it has a first commit, with one line in the
   description: `Claims: TODO-1012, TODO-1013`. CI
   (`.github/workflows/team.yml`) fails the pull request whose run it is
   when it claims no to-do item, or claims one that another open pull
   request also claims; one of the two then drops the claim. Work with no
   to-do item yet first gets one: a handoff row (section 5, item 3) is a
   to-do row too. A challenge pull request carries
   `<!-- claims: exempt -->`; a pull request a bot opens (a dependency
   update) is not checked. When one of two pull requests drops a double
   claim, the other re-runs its `claims` check (or gets any push) to turn
   green.
2. **Agent reviews first.** The reviews of `docs/process.md`, "Reviews, by
   tier", run as in one-person mode, and their findings are fixed or
   answered while the pull request is a draft.
3. **Ready, by the person.** The person the thread works for marks the
   pull request ready themselves; a session never does in team mode. For a
   pull request in the person's own area this is their sign-off. The full
   CI run starts, and the code host asks the CODEOWNERS of the changed
   files for their review.
4. **People review while the full run goes.** A push after an approval (a
   fix the full run or a reviewer asked for) dismisses the approvals; the
   thread asks the reviewers again, and the steward waits. Whether merging
   `main` into the branch just before its turn dismisses them too is read
   live when team mode is turned on (section 9); if it does, the steward
   asks for the approvals again in the same message as the merge order.
5. **Merge.** The steward (the deputy, for the steward's own) merges in the
   order of the merge-order issue, after the check of section 3, item 1.
6. **Sessions never approve, never mark ready and never merge** in team
   mode, and the delegated merge of `docs/coordinator.md`, section 6, item
   11, is off. Only people do. No code host plan enforces this while
   sessions act under their person's login (section 9): it is a rule every
   session follows, written in each agent's "read first" list.
7. **Merge summary and minutes.** The merge summary is written before the
   people review, for them to read. Each reviewer gives the minutes they
   spent in their approving review; the steward lists them in the merge
   comment, where the chronicler reads them.

## 5. Each person's Claude project

1. Each person runs their own Claude project on the repository, with their
   own coordinator, threads and project memory. Its project instructions
   give the person's login, and nothing else about the team: a session
   reads the person's roles with `python3 scripts/ci/team.py --waiting`,
   and stops and asks when that login is not in the team file.
2. Each coordinator follows `docs/coordinator.md` for its own person's
   work. What its notebook holds that others need is shared instead:
   1. A ruling that binds other people's threads is posted the same day as
      one comment on a pinned issue, "Standing rulings", then written into
      the repository as today.
   2. Facts about machines and accounts go into a document of the
      repository, never a secret.
3. **Handoffs.** Work for another role is a to-do row whose Owner is that
   role. An issue may tell its owner, with the to-do ID in its title,
   closed by the receiving thread as a `sync` issue is
   (`docs/coordinator.md`, section 10, item 9). No issue for a role owned by
   `agent`: the person who needs the work runs the agent. A handoff starts a
   thread only when the receiving person says so. In team mode,
   `team.py --check` refuses an open to-do row whose Owner is not a role of
   the team file, so a handoff is never lost to a typo.

## 6. Numbers

Each person's coordinator takes numbers only from its own slices in the
team file, never from the shared "next free number" of
`docs/process.md`, "Parallel threads": several coordinators share no
memory, so a shared counter would race. A person who uses up a slice asks
the product owner for another, in a pull request to the team file. CI's
duplicate check stays as the backstop.

## 7. Merging, CI and the shared watch

1. **Merge order.** The steward's coordinator keeps the merge-order issue.
   Each entry names whose thread must act next and by when; an entry that
   waits past that is skipped, as a red one is. Only the steward's
   coordinator writes the issue; the others read it.
2. **Merge batches are off** in team mode until a team has tried them.
3. **Stop the line.** A red `main` stops every coordinator, and its fix
   belongs to the author of the pull request that broke it; the steward
   posts it on the merge-order issue. A pull request stuck for more than a
   day stops only its author's new threads.
4. **Watches.** Each person's watch reports what is assigned to them or to
   their roles, and at each pass also reads the state of `main` itself, the
   merge-order issue and the new comments on "Standing rulings". The
   steward's watch also reports everything nobody is assigned to, stuck
   pull requests and `sync` issues. A watch never starts work on an issue
   assigned to someone else.
5. **The start-of-task sweep** of `CLAUDE.md`, rule 8 (closing the to-do
   items of merged pull requests), is the steward's coordinator's only.
6. **When the steward is away**, the deputy takes all the steward's duties,
   on the steward's word on the merge-order issue or after two working
   days without a merge or an answer. A red `main` nobody picked up within
   the same wait goes to the steward, or to the deputy standing in.

## 8. Challenges, usage and the to-do view

1. **Challenges.** The challenger tags each finding with its area (a role
   of the team file), and the answers file adds a "Triaged by" column;
   triage as section 3.
2. **Usage.** Each coordinator writes its own monthly usage record, roles
   `coordinator` and `watch`, with `person=<login>`
   (`.claude/agents/chronicler.md`); thread records carry it too. The
   steward's monthly report adds them up (`scripts/ci/usage.py report`
   prints a table per person when records carry one) and names the people
   with no record for the month.
3. **The to-do view.** The Owner column holds roles or `product-owner`
   (rows written in one-person mode with the owner's name count as
   `product-owner`). `scripts/ci/todo_view.py` prints one "Waiting on"
   block per person, with the open items of the roles they own; items of
   roles owned by `agent` stay in "Team work". `--owner <login>` keeps that
   person's "Waiting on" block only.

## 9. Code host settings

What the kit's rules need from the code host, read from its documentation
on 2026-12-12, not yet on a live repository; the cells marked "read live"
are the ones a project checks first:

| Rule | Free plan, private | Public repository | Paid plan, personal account | Organisation on a paid plan |
|---|---|---|---|---|
| CODEOWNERS asks for reviews | No | Yes | Yes | Yes |
| A code owner's approval is required (ruleset) | No | Yes | Yes | Yes |
| Only the steward and deputy can merge | No | No | No | Yes, read live |
| An author cannot approve their own pull request | Yes | Yes | Yes | Yes |
| Admins bound by the rules | — | With no bypass | With no bypass | With no bypass |
| Sessions never approve or merge | Not enforced | Not enforced | Not enforced | Not enforced |
| Merging `main` keeps approvals | Read live | Read live | Read live | Read live |

1. **The supported set-up is an organisation on a paid plan**, with two
   rulesets on `main`, because a person allowed to bypass one ruleset
   bypasses all of its rules:
   1. **Reviews**, which nobody may bypass: a pull request is required; a
      review from code owners is required; approvals are dismissed on a
      new push; the checks `docs` and `claims` are required.
   2. **Who merges**: updates to `main` are restricted, with the steward
      and the deputy as the only ones allowed.
2. The product owner reads each setting once on the live repository when
   team mode is turned on, and writes the result in the team file's "Code
   host plan" line (`docs/process.md`, "Independent challenge", step 7).
   Whoever holds the "Repository settings" duty can change the rulesets;
   a change is announced on "Standing rulings".
3. On any other plan the rules above are only written, not enforced; the
   product owner accepts that in writing in the team file, or moves the
   repository.

## 10. Turning team mode on and off

1. **At the start:** `scripts/kit/init.py --team --owner-login <login>`
   writes the team file from the template above, with the product owner's
   login in place of `owner-login`, and `Team mode: off`.
2. **On:** in one pull request, with a blind challenge (a change to the
   roles):
   1. First, on the code host: invite the people (a code owner without
      write access is ignored by the code host), create the labels
      (`handoff`, `sync`) and the pinned "Standing rulings" and
      merge-order issues.
   2. In `docs/team.md` (copied from the template above if `init.py` did
      not write it): the second person and the deputy steward, the role
      owners and their paths, the slices, and `Team mode: on`.
   3. `python3 scripts/ci/team.py --write`, then commit the team file and
      `.github/CODEOWNERS` together.
   4. After the merge: the rulesets of section 9, and one Claude project
      per person (section 5).
3. **Off:** a pull request that sets `Team mode: off` (or removes the team
   file) and removes `.github/CODEOWNERS`; before it merges, close the
   claims (open drafts), the handoff issues and the pinned issues. One-person
   mode then applies again, with the product owner as {{OWNER}}.
