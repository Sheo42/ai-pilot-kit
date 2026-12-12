# Team mode

How {{PROJECT}} runs when several people share the work, each owning one or
more roles (business analyst, architect, tester...). It is a layer on top of
`docs/process.md` and `docs/coordinator.md`, not a second process: what this
file does not change stays as written there.

## 1. When it applies

1. Team mode is on when `docs/team.md` exists and names two or more
   distinct logins. With no team file, or a team file that names one
   person, the project is in one-person mode and this file does not apply.
   `python3 scripts/ci/team.py --check` says which mode the project is in.
2. Where this file and `CLAUDE.md`, `docs/process.md`, `docs/coordinator.md`
   or an agent file differ on who decides, approves, triages or merges, this
   file wins. In those files, read "{{OWNER}}" as the person this file names
   for that decision.
3. The seven roles stay, with their agent files, in both modes. A role owned
   by a person is still prepared by its agent; a role owned by `agent` works
   exactly as in one-person mode.
4. Untried as of 2026-12-12: written from a design and its blind challenge,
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

Team mode is on when this file names two or more people (docs/team-mode.md).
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

## Number slices

| Login | To-do | ADR | Migrations |
|---|---|---|---|
| `owner-login` | 1000-1999 | 100-199 | 100-199 |
```
<!-- /team-template -->

How to fill it:

1. **People and duties.** One login per duty. The deputy steward is another
   person than the merge steward. On a repository owned by a personal
   account, "Repository settings" is that account.
2. **Roles.** The owner is one or more logins, or `agent`. A person-owned
   role names its paths (folder patterns as in CODEOWNERS, real ones: add
   the test and source folders once the stack is chosen) and a second
   approver, because the code host refuses an author's approval of their
   own pull request. A role owned by `agent` gets no CODEOWNERS line: its
   agent review covers it. Every file no line names falls to the product
   owner (the generated file starts with `*`).
3. **Number slices.** One row per person, one column per kind of number the
   project uses (to-do, ADR, migration, use case, a requirements module).
   Slices never overlap; `team.py` checks it.

## 3. Who decides what

| Decision | Who | Recorded by |
|---|---|---|
| Approve a requirement, change scope, accept a risk, sign off a phase gate, deploy | Product owner | Their approving review on the pull request |
| Change the process, a role, an agent, CI or the team file | Product owner | Their approving review |
| Accept an ADR | Architect owner; the product owner when the architect is `agent` | Their approving review |
| Approve the rest of an area | That area's owner in the team file | Their approving review |
| Merge | The merge steward; the deputy for the steward's own pull requests | The merge |
| Triage a challenge finding | The owner of the area the challenger tagged; the product owner for a finding in two areas or none, and for every finding of a global challenge | The "Triaged by" column of the answers file |
| A round-limit decision, deleting a flaky test | The owner of the area | The to-do item |
| A new rule after a miss, keeping or dropping a lesson | Product owner | The to-do item |
| Repository settings, restarting the CI runner | The logins the team file names for them | — |

1. **Merging records, it does not approve.** In one-person mode a merge
   approves the requirements and accepts the ADRs a pull request holds. In
   team mode the decider's approving review does; the steward merges only
   once every decider has approved the latest commit. Only a merge of
   `main` may come after an approval.
2. **When the area's owner is the author** (the usual case: sessions open
   pull requests under their person's login), marking the pull request
   ready is the author's sign-off, and the second approver of the team file
   approves.
3. **A ruling** names its author and its area. A ruling outside its
   author's area needs the product owner.

## 4. A pull request, start to merge

1. **Claim.** The thread opens its pull request as a draft at the start of
   the task, with one line in the description: `Claims: TODO-1012,
   TODO-1013`. CI fails the newer of two open pull requests that claim the
   same to-do ID, naming the older one (`.github/workflows/team.yml`). A
   merge batch or a challenge pull request carries
   `<!-- claims: exempt -->`. Work with no to-do ID yet is claimed by its
   handoff row (item 6).
2. **Agent reviews first.** The reviews of `docs/process.md`, "Reviews, by
   tier", run as in one-person mode, and their findings are fixed or
   answered.
3. **Then the people, while it is still a draft.** The thread asks the
   area's owners and second approvers for their review by name: the code
   host does not ask code owners to review a draft. Changes they ask for are
   made in the draft, so they cost no full CI run.
4. **Ready.** The pull request is marked ready once its human reviewers
   have approved; the full CI run starts and the code host's rules check
   the approvals again.
5. **Merge.** The steward (the deputy, for the steward's own) merges in the
   order of the merge-order issue.
6. **Sessions never approve and never merge** in team mode, and the
   delegated merge of `docs/coordinator.md`, section 6, item 11, is off.
   Only people approve and merge. Assumption (2026-12-12): sessions act
   under their person's login, so the code host shows that person as the
   author; read once on the live repository when team mode is turned on.

## 5. Each person's Claude project

1. Each person runs their own Claude project on the repository, with their
   own coordinator, threads and project memory. Its project instructions
   say who the person is (their login) and the roles they own; the code
   host login a session runs under is only a cross-check.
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
   thread only when the receiving person says so.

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
3. **Stop the line.** A red `main` stops every coordinator: the steward
   posts it on the merge-order issue, and its fix belongs to the author of
   the pull request that broke it. A pull request stuck for more than a day
   stops only its author's new threads.
4. **Watches.** Each person's watch reports what is assigned to them or to
   their roles. The steward's watch also reports everything nobody is
   assigned to, stuck pull requests and `sync` issues. A watch never starts
   work on an issue assigned to someone else.
5. **The start-of-task sweep** of `CLAUDE.md`, rule 8 (closing the to-do
   items of merged pull requests), is the steward's coordinator's only.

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
3. **Review minutes.** Each reviewer notes their minutes in their approving
   review; the steward adds them up in the merge summary.
4. **The to-do view.** The Owner column holds roles or `product-owner`
   (rows written in one-person mode with the owner's name count as
   `product-owner`). `scripts/ci/todo_view.py` prints one "Waiting on"
   block per person, with the open items of the roles they own; items of
   roles owned by `agent` stay in "Team work". `--owner <login>` keeps that
   person's "Waiting on" block only.

## 9. Code host settings

What the kit's rules need from the code host, read from its documentation
on 2026-12-12 (not yet on a live repository):

| Rule | Free plan, private | Public repository | Paid plan, personal account | Organisation on a paid plan |
|---|---|---|---|---|
| CODEOWNERS asks for reviews | No | Yes | Yes | Yes |
| A code owner's approval is required (ruleset) | No | Yes | Yes | Yes |
| Only the steward and deputy can merge | No | No | No | Yes |
| An author cannot approve their own pull request | Yes | Yes | Yes | Yes |
| Admins bound by the rules | — | With "no bypass" | With "no bypass" | With "no bypass" |

1. **The supported set-up is an organisation on a paid plan.** Its ruleset
   on `main`: pull request required; review from code owners required;
   stale approvals dismissed on a new push; merges restricted to the
   steward and the deputy; nobody may bypass. The product owner reads each
   setting once on the live repository when team mode is turned on and
   writes the result in the team file's "Code host plan" line
   (`docs/process.md`, "Independent challenge", step 7).
2. On any other plan the rules above are only written, not enforced; the
   product owner accepts that in writing in the team file, or moves the
   repository.

## 10. Turning team mode on and off

1. **On, at the start:** `scripts/kit/init.py --team --owner-login <login>`
   writes the team file from the template above, with the product owner's
   login in place of `owner-login`. Team mode starts when a second person's
   login is added (the deputy steward, a role owner); then run
   `python3 scripts/ci/team.py --write`.
2. **On, later:** copy the template above to `docs/team.md`, fill it (the
   product owner's login in place of `owner-login`), run
   `python3 scripts/ci/team.py --write`, and commit both in one pull
   request with a blind challenge (a change to the roles). Then, on the code
   host: invite the people, create the labels (`handoff`, `sync`), the
   pinned "Standing rulings" and merge-order issues, and the ruleset of
   section 9. Each person sets up their Claude project (section 5).
3. **Off:** a pull request that removes `docs/team.md` and
   `.github/CODEOWNERS`; before it merges, close the claims (open drafts)
   and handoff issues, and the pinned issues. One-person mode then applies
   again, with the product owner as {{OWNER}}.
