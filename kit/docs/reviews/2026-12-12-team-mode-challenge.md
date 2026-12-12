Commit read: 267b957 (branch `claude/project-thread-lq403i`, pull request 36, "Team mode: several people owning roles, opt-in").

# Independent challenge: team mode (code pull request)

## What was read and run

1. Read: `KIT.md`, `CLAUDE.md`, `docs/process.md`, `docs/coordinator.md`,
   `docs/reviews/README.md`, the pull request description, and the whole
   change against `main` (review files left out until the findings below
   were written).
2. Tests: `python3 -m pytest -q scripts/ci/tests` gives 161 passed.
3. One-person mode, tried by hand: `todo_view.py` on this branch and on
   `main` print the same bytes for the kit's `docs/todo/`; `team.py` passes
   with no team file and with the one-login template; a team file made from
   the template passes the Markdown lint.
4. Team mode, tried by hand with a scratch script against `team.parse`,
   `validate`, `codeowners` and `check_claims`: findings 1, 4, 5, 6 and 16
   quote what it printed.
5. Platform settings: no team repository exists, so nothing in section 9 of
   `docs/team-mode.md` could be read on a live state. Findings 1, 7 and 8
   rest on how the code host is documented to behave and are marked "not
   read live"; they belong with TODO-022.
6. Judge files: `check-docs.sh` gains a check, `todo_view.py` and
   `usage.py` gain a team branch, the agents and `CLAUDE.md` gain one
   pointer each. None weakens an existing check. Finding 4 is about the new
   check itself passing when it should fail.
7. Checklist of `docs/process.md`: to-do items (TODO-020 to 022), changelog
   and judge files are there; glossary gaps are in finding 20. Requirement
   IDs, traceability and Bug rows do not apply to the kit (`KIT.md`, rule 4).

## Findings

### 1. High: the catch-all CODEOWNERS line has no second approver

1. **Where:** `scripts/ci/team.py`, `codeowners()` (`* @<product owner>`);
   `docs/team-mode.md`, section 2, item 2 and section 9, item 1.
2. **Why it matters:** the generated file starts with `* @login-a` alone.
   The product-owner row's second approver is added to the row's own paths
   only. With "review from code owners required" and "nobody may bypass",
   a pull request opened under the product owner's login that touches any
   file no role names (source, tests, `docs/todo/`, `docs/glossary.md`,
   `README.md`) needs a code owner's approval, the only code owner is its
   author, and the code host refuses an author's own approval. Rule 9 of
   `CLAUDE.md` makes every pull request touch `docs/todo/`, so every pull
   request of the product owner is blocked. `validate()` already refuses a
   person-owned role with no second approver for this reason; the
   catch-all escapes it. Not read live.
3. **Fix:** write the catch-all as the product-owner row's owners and
   second approvers; add a test that every generated line names two
   people.
4. **Suggested verdict:** accept.

### 2. High: the code host does not ask the person section 3 names as decider

1. **Where:** `docs/team-mode.md`, section 3 (table and item 1), against
   the template of section 2 and `codeowners()`.
2. **Why it matters:** the table says the product owner approves a
   requirement, a change of scope, an accepted risk and a phase gate, by
   their approving review. The template gives `docs/requirements/` to the
   business analyst and `docs/security/` to the security engineer. Once a
   person owns one of those roles, the last matching line wins and the
   required approval is that person's or their second approver's; the
   product owner is not asked. The kit's first rule (only the owner
   approves requirements) loses its enforcement exactly when team mode is
   used as intended. Three more gaps of the same kind:
   1. A line names owner and second approver together, so either approval
      satisfies the code host. "That area's owner approves" is not
      enforced when a third person is the author.
   2. "The steward merges only once every decider has approved the latest
      commit": no script prints the deciders of a pull request, so the
      steward works them out by hand from the table and the diff.
   3. A decision that is not a path (accept a risk, sign off a gate) has
      no line at all.
3. **Fix:** either add the product owner to the lines of the paths whose
   decision is theirs (a "Decider" column in the Roles table, or a fixed
   list in `team.py`), or change the table so the area's owner approves
   requirements in their area. In both cases add
   `team.py --deciders <base>` that prints, for a diff, who must approve,
   and have the steward's merge step cite its output.
4. **Suggested verdict:** accept (question 2 picks the variant).

### 3. High: "sessions never approve and never merge" and the author's sign-off have no signal

1. **Where:** `docs/team-mode.md`, section 3, item 2; section 4, items 4
   and 6; `docs/coordinator.md`, section 6, item 1.
2. **Why it matters:** sessions act under their person's login (the
   assumption of section 4, item 6), so the code host cannot tell a
   person's approval or merge from their session's. Section 9 lists what
   each plan enforces and leaves this rule out, as if it were not a
   platform matter. Worse, when the area's owner is the author, "marking
   the pull request ready is the author's sign-off", and in
   `docs/coordinator.md` the thread marks a pull request ready. Section 4,
   item 4 is in the passive ("is marked ready") and does not say who. So
   the owner's decision on their own area can be recorded by a session
   with no act of the person; the only human check left is the second
   approver.
3. **Fix:** say in section 9 that no plan enforces this rule while
   sessions use the person's login. Make the author's sign-off an act a
   session is told never to do: the person marks the pull request ready
   themselves, or writes "Signed off at `<commit>`", and section 4, item 4
   names the person. Add to each agent's team-mode line that a session
   never marks a pull request ready on a person's behalf in team mode. If
   real enforcement is wanted, sessions need their own identity, which
   reopens the login ruling.
4. **Suggested verdict:** accept the wording; defer the identity question
   to the first team project (TODO-021).

### 4. Medium: a misread team file turns team mode off silently, and CI passes

1. **Where:** `scripts/ci/team.py`, `logins_in()`, `Team.active`, `main()`;
   the "read first" line of every agent and of `CLAUDE.md`.
2. **Why it matters:** only backticked values count as logins. Tried:
   1. A second person written without backticks (`lee-dev`, `@lee-dev`):
      "One-person mode: names 1 login(s)", exit 0.
   2. The file wrapped in a code fence, or a table lost: zero logins,
      exit 0, though `parse()` recorded errors.
   3. `` `agent` `` as a second approver, or the same login in two
      letter cases: counted as a second person, team mode on.

   A session reads the file by eye ("names two or more people") and
   follows the team rules, while every script reports one-person mode: no
   CODEOWNERS check, no claim check, the old to-do view. The check that
   should catch a broken team file is the one that goes quiet.
3. **Fix:** make the mode explicit: a line `Team mode: on` or `off` in the
   team file, with `--check` failing when it says on and fewer than two
   logins are read, when `parse()` has errors, or when a Login, Owner or
   Second approver cell holds text that is neither `—`, `agent` nor a
   backticked login. Compare logins without case; refuse `agent` as a
   login. Agents then read the mode from `team.py --check`, not by eye.
4. **Suggested verdict:** accept.

### 5. Medium: a person's second number slice replaces the first

1. **Where:** `scripts/ci/team.py`, `parse()` (`team.slices[kind][login]`);
   `docs/team-mode.md`, section 6.
2. **Why it matters:** section 6 says a person who uses up a slice asks
   for another. A second row for the same login overwrites the first in
   the dictionary (tried: `login-b` 2000-2999 then 1500-1600 leaves only
   1500-1600), so the overlap check no longer sees the first slice. Also,
   nothing checks that a number a pull request adds lies in its author's
   slice; the duplicate check catches a clash only after both merged or
   when the second one runs.
3. **Fix:** keep a list of ranges per login and kind, and accept several
   ranges in one cell; test it. Later, have `check_docs.py` compare new
   range files with the slices of the pull request's author (`PR_AUTHOR`
   is already passed to the job).
4. **Suggested verdict:** accept the first part; defer the author check.

### 6. Medium: the claim check fails the wrong pull request in one order, and only when it next runs

1. **Where:** `scripts/ci/team.py`, `check_claims()`;
   `.github/workflows/team.yml`; `docs/team-mode.md`, section 4, item 1.
2. **Why it matters:** "newer" is the higher pull request number, not the
   later claim. Tried: number 12 claims TODO-1013 and passes; number 9
   then adds the same claim to its description and also passes. Number 12
   turns red only at its next push or edit, though it claimed first, and
   nobody is told in the meantime. The workflow is not in the ruleset of
   section 9, so a red claim check blocks nothing. The request reads 100
   open pull requests (written down as an assumption).
3. **Fix:** on a duplicate, fail the pull request whose run it is,
   whichever is older, naming the other; the description edit that adds
   the second claim is then the run that fails. Add the check to the
   required checks of section 9. Test the "older number claims later"
   case.
4. **Suggested verdict:** accept.

### 7. Medium: nothing requires a claim, and a claim written another way is not seen

1. **Where:** `scripts/ci/team.py`, `CLAIMS`, `claimed()`;
   `docs/team-mode.md`, section 4, item 1.
2. **Why it matters:** a pull request with no `Claims:` line passes, so
   the rule "the thread opens its pull request as a draft with one line"
   has no signal. `**Claims:**`, `- Claims:` and `claims:` claim nothing
   (tried), silently. The same item has three loose ends: "claimed by its
   handoff row (item 6)" points to the item about sessions, while handoffs
   are section 5, item 3, and a handoff row is itself a to-do row with an
   ID; a merge batch is exempt though section 7 turns batches off; and a
   pull request needs a first commit before it can be opened, which the
   item does not say.
3. **Fix:** in team mode, fail a pull request that has neither a claim
   with at least one to-do ID nor the exempt marker; match the line
   without case and after list or bold marks. Correct the cross-reference
   and drop the merge batch from the exemption.
4. **Suggested verdict:** accept.

### 8. Medium: people review before the full CI run, and any later push may undo their approvals

1. **Where:** `docs/team-mode.md`, section 3, item 1; section 4, items 3
   and 4; section 9, item 1.
2. **Why it matters:** the kit counts cost in minutes of human review.
   The flow asks for every human approval on the draft, then starts the
   full run. A full run that fails needs a fix push; with "stale approvals
   dismissed on a new push" each decider approves again. The merge order
   then has the next pull request merge `main` into its branch just before
   its turn; section 3 says "only a merge of `main` may come after an
   approval", but whether the code host keeps an approval across such a
   merge was not read. If it does not, every pull request loses its
   approvals at the moment it is due to merge.
3. **Fix:** read the behaviour once on a live repository (TODO-022) and
   write the result in section 9. Until then say what happens when an
   approval is dismissed: who asks again, and that the steward waits.
   Consider marking ready after the agent reviews, so the full run and
   the people's review go in parallel and people approve a commit the
   full run has seen.
4. **Suggested verdict:** accept the read and the wording; question 6 for
   the order.

### 9. Medium: the ruleset of section 9 asks for two things one ruleset may not give together

1. **Where:** `docs/team-mode.md`, section 9, table row "Only the steward
   and deputy can merge" and item 1.
2. **Why it matters:** as documented, a ruleset limits who may update a
   branch through its bypass list: the people allowed are the ones who
   bypass. A person on that list bypasses the other rules of the same
   ruleset too, the required reviews included. "Merges restricted to the
   steward and the deputy" and "nobody may bypass" then contradict each
   other, and the steward could merge without approvals. The table states
   "Yes" for the supported plan as a fact. Also, whoever holds the
   "Repository settings" duty can change the ruleset at any time, with no
   signal to the team. Not read live.
3. **Fix:** describe two rulesets (reviews and checks with no bypass;
   updates restricted, with the steward and deputy as the only bypass), or
   the older branch protection setting that restricts who can push, and
   mark the row "to be read" until TODO-022 is done. Have the steward's
   watch report a change to the rules if the code host exposes one.
4. **Suggested verdict:** accept.

### 10. Medium: no watch is told to read the shared issues

1. **Where:** `docs/team-mode.md`, section 5, item 2; section 7, items 1,
   3 and 4.
2. **Why it matters:** a red `main` "stops every coordinator" once the
   steward posts it on the merge-order issue; a ruling binds other threads
   once it is a comment on "Standing rulings"; a merge-order entry names
   whose thread must act and by when. But each person's watch reports only
   what is assigned to them or their roles. Nothing makes another
   coordinator read either pinned issue, so the three rules depend on a
   signal nobody receives.
3. **Fix:** in section 7, item 4, add that every watch reads the
   merge-order issue and the new comments on "Standing rulings" at each
   pass, and reads the state of `main` itself, without waiting for the
   steward's post.
4. **Suggested verdict:** accept.

### 11. Medium: bootstrap step 7 cannot be done

1. **Where:** `docs/method/bootstrap.md`, "First pull request", step 7;
   `scripts/kit/init.py`.
2. **Why it matters:** step 1 runs `init.py`, which deletes itself and
   refuses a second run; step 6 merges. Step 7 then says "run `init.py`
   with `--team --owner-login <login>`". A new team project following the
   checklist in order hits this at once.
3. **Fix:** move the option to step 1 ("with `--team --owner-login` when
   several people will own roles"), and make step 7 the second person, the
   CODEOWNERS file and the code host steps, pointing to section 10, item 2
   for a project that decides later.
4. **Suggested verdict:** accept.

### 12. Medium: almost every pull request still needs the product owner

1. **Where:** template of `docs/team-mode.md`, section 2 (`developer` and
   `pr-reviewer` with no path, no line for `docs/todo/`,
   `docs/glossary.md`, `docs/reviews/`); `codeowners()`.
2. **Why it matters:** every pull request updates `docs/todo/`, and most
   add a glossary term or a review file. These fall to the catch-all, so
   the product owner is a required approver of nearly every pull request,
   whatever area it is in. "Approve the rest of an area: that area's
   owner" then saves the product owner nothing, and their review minutes
   are the cost the kit counts.
3. **Fix:** give the shared record files a line that names every person
   (any one of them may approve), written by `team.py` from a "shared"
   row, or say plainly that the product owner approves every pull request
   and why.
4. **Suggested verdict:** accept (question 8).

### 13. Low: the steward's absence has no rule

1. **Where:** `docs/team-mode.md`, section 3 (Merge row); section 7,
   items 1, 3 and 5.
2. **Why it matters:** the deputy merges only the steward's own pull
   requests. When the steward is away nobody merges, nobody writes the
   merge-order issue and nobody runs the start-of-task sweep. In the same
   way the fix of a red `main` "belongs to the author" with no fallback
   when the author is away.
3. **Fix:** the deputy takes all the steward's duties when the steward
   says so on the merge-order issue, or after a stated wait; a red `main`
   nobody has picked up within the same wait goes to the steward.
4. **Suggested verdict:** accept.

### 14. Low: one-person mode is not byte-for-byte as before in three places

1. **Where:** `scripts/ci/usage.py` (`FIELDS`); `.github/workflows/team.yml`.
2. **Why it matters:** the promise is that nothing changes without a team
   file naming two people.
   1. `usage.py backfill` now writes a `person` column, empty, in every
      project.
   2. The `team` workflow starts a job with a checkout on every pull
      request event, description edits included, on the project's runner,
      in one-person projects too; only its last step is skipped.
   3. With a one-login team file (`init.py --team` before the second
      person), that step calls the code host's API before `team.py`
      prints "one-person mode".

   None is harmful; each is a difference the description says does not
   exist.
3. **Fix:** write the `person` column only when a record carries one; move
   the claim step into the existing `docs` workflow (which would need the
   `edited` event) or say in the changelog that the job runs and why; test
   the backfill header in one-person mode.
4. **Suggested verdict:** accept the column; defer the workflow.

### 15. Low: the Owner column has no check in team mode

1. **Where:** `scripts/ci/todo_view.py`, `owners_of()`, `render_team()`;
   `scripts/ci/check_docs.py`; `docs/team-mode.md`, section 8, item 4.
2. **Why it matters:** "the Owner column holds roles or `product-owner`",
   but a misspelt role, a login or a display name other than the product
   owner's lands in "Team work" without a word. A handoff (a to-do row
   owned by a role) is the only way work crosses people, so a typo loses
   it. `--owner` also fails for a person who holds a duty or is a second
   approver but owns no role.
3. **Fix:** in team mode, `check_docs.py` refuses an open row whose Owner
   names something that is not a role of the team file; `--owner` prints
   an empty block for a login the team file names in any place.
4. **Suggested verdict:** accept.

### 16. Low: small gaps in the team file parser

1. **Where:** `scripts/ci/team.py`, `parse()`, `validate()`, `LOGIN`,
   `specificity()`; `scripts/kit/init.py`, `LOGIN`.
2. **Why it matters:**
   1. Two rows for the same role or duty: the later one wins silently.
   2. A deputy steward is required as soon as team mode is on (tried: a
      second person who only owns a role gives "'Deputy steward' names no
      login"), which section 10, item 1 does not say.
   3. A login with an underscore is refused; some managed accounts have
      one.
   4. A nested path (`docs/requirements/auth/` under
      `docs/requirements/`) is accepted, and the outer role's owner is
      then never asked for those files: the case the duplicate-path error
      says it prevents.
   5. A path cell entry without backticks is dropped silently when
      another entry has them.
   6. The code host ignores a line whose owner has no write access;
      section 10, item 2 commits CODEOWNERS before the people are invited.
3. **Fix:** refuse duplicate rows; say in section 2 that the deputy is
   required; allow the underscore; print a note for nested paths naming
   who is no longer asked; refuse unbackticked path text; put "invite the
   people" before the pull request in section 10.
4. **Suggested verdict:** accept 1, 2, 5 and 6; defer 3 and 4.

### 17. Low: a session learns who it is from outside the repository

1. **Where:** `docs/team-mode.md`, section 5, item 1; section 2, first
   line.
2. **Why it matters:** the project instructions name the person and "the
   roles they own", a second copy of what the team file is "the one
   place" for; the two can drift. Nothing says what a session does when
   its instructions name no login, or a login the team file lacks.
3. **Fix:** the instructions give the login only; the session reads its
   roles with `team.py --waiting`, and stops and asks when its login is
   not in the team file.
4. **Suggested verdict:** accept.

### 18. Low: two usage rules are done by hand

1. **Where:** `docs/team-mode.md`, section 8, item 2; `scripts/ci/usage.py`.
2. **Why it matters:** the report "names the people with no record for
   the month", but `usage.py` does not read the team file, so the steward
   does it by eye; a misspelt `person=` becomes a new row in the table.
3. **Fix:** in team mode, `usage.py report` lists the team file's logins
   with no record in the month and flags a `person` the team file does
   not name.
4. **Suggested verdict:** defer to the first team project.

### 19. Low: the merge summary and review minutes do not fit the new order

1. **Where:** `docs/team-mode.md`, section 8, item 3; `docs/process.md`,
   "Reviews, by tier" and the checklist, item 4.
2. **Why it matters:** the merge summary is written for the person who
   decides, before they review. In team mode the steward adds the
   reviewers' minutes to it after the approvals, and nothing says who
   reads it then, or whether editing the description after approval is
   allowed (it re-runs the claim check, not the reviews).
3. **Fix:** keep the merge summary as the deciders' reading before they
   approve; record minutes in the usage record or a comment at merge, not
   in the summary.
4. **Suggested verdict:** accept.

### 20. Low: glossary

1. **Where:** `docs/glossary.md`; `docs/team-mode.md`.
2. **Why it matters:** rule 10 of `CLAUDE.md`. "Ruleset", "decider",
   "area", "Standing rulings" and "merge-order issue" are used as terms
   with no entry; "Deputy steward" sits before "Dependency update pull
   request", out of alphabetical order.
3. **Fix:** add the entries (or fold them into "Team mode, team file" and
   "Merge order"); move the row.
4. **Suggested verdict:** accept.

## Compared with the code review

Read after the findings above were written:
`kit/docs/reviews/2026-12-12-team-mode-code-review.md` (8 findings, all
answered as fixed). The design's own blind challenge is not in the
repository, so its 27 findings could not be compared; the pull request
description quotes the owner's answer "keep the person login", which
finding 3 respects and question 3 does not reopen.

1. No finding above is a full duplicate of a code review finding.
2. Finding 14, part 1 (the empty `person` column) is a side effect of the
   fix to code review finding 3; the column should stay, written only when
   a record names a person.
3. Finding 15, second part (`--owner` for a person who owns no role)
   partly overlaps code review finding 6, whose fix made an unknown login
   exit 2; the remaining case is a login the team file does name.
4. Finding 16, part 4 (nested paths) is next to code review finding 4
   (the same path in two roles), which was fixed for exact duplicates
   only.
5. Finding 20, the order of "Deputy steward", repeats code review finding
   8 for one row its fix missed: duplicate for that row.

## Questions for the owner

1. Should the catch-all CODEOWNERS line carry the product owner's second
   approver, so the product owner's own pull requests can be approved
   (finding 1)? Suggested answer: yes.
2. When a person owns the business analyst role, who approves a
   requirement: (a) the product owner, added by `team.py` to the
   requirement paths, or (b) that person, with the table of section 3
   changed (finding 2)? Suggested answer: (a), since rule 1 of `CLAUDE.md`
   stays true and the cost is one more approval on requirement pull
   requests only.
3. Sessions keep their person's login, so "sessions never approve, merge
   or sign off" cannot be enforced. Is it enough to say so in section 9
   and to make the author's sign-off an act of the person (marking ready
   themselves), with the identity question left to the first team project
   (finding 3)? Suggested answer: yes.
4. Should the team file say `Team mode: on` in so many words, with CI
   failing when it says on and fewer than two logins are read (finding
   4)? Suggested answer: yes.
5. In team mode, should a pull request with neither a claim nor the
   exempt marker fail, and the claim check be a required check (findings
   6 and 7)? Suggested answer: yes to both.
6. Should a pull request be marked ready after the agent reviews, so
   people review while the full run goes, instead of approving a draft
   first (finding 8)? Suggested answer: yes, unless the live read shows
   that the code host keeps approvals across a fix push, which is
   unlikely.
7. May the deputy take all the steward's duties when the steward is away,
   on the steward's word or after two working days (finding 13)?
   Suggested answer: yes.
8. Should `docs/todo/`, `docs/glossary.md` and `docs/reviews/` be owned by
   every person, so one approval from anyone covers them and the product
   owner is not a required approver of every pull request (finding 12)?
   Suggested answer: yes.
9. Is the empty `person` column in the one-person backfill file, and the
   extra `team` job on every pull request, acceptable as they are
   (finding 14)? Suggested answer: remove the column when no record names
   a person; keep the job and say so in the changelog.

Recheck 2026-12-12, commit 65433d6: only the triaged fixes, tests 168 passed, one-person mode unchanged; four left-overs: (1) finding 4: a team file whose mode line is missing, doubled or written another way (bold, text after "on") still gives "One-person mode", exit 0, and the "more than one line" error is never printed; (2) finding 4: the agent files say "`docs/team.md` says `Team mode: on`" and do not point to `team.py --check`, only `CLAUDE.md` does; (3) finding 16, part 3: `scripts/kit/init.py` still refuses a login with an underscore; (4) side effect of finding 7: a pull request a bot opens (dependency update) has no claim line and fails the required `claims` check, which section 4 does not say.

Recheck 2026-12-12, commit 41251a7: only the fixes of the recheck's left-overs (the four, plus the "Deputy steward" glossary row and the re-run of `claims` after a dropped double claim), tests 173 passed.
