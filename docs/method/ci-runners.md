# Where CI runs

The checks of `.github/workflows/docs.yml` are scripts any computer can run.
This page says which computer: GitHub's hosted runners or a self-hosted
runner, and how one machine can serve several repositories.

## Rules

1. **A public repository never uses a self-hosted runner.** A pull request
   from a fork would run its code on the runner's machine. A public
   repository runs on GitHub's hosted runners, which cost nothing there.
2. **A private repository** runs on the hosted runners while its plan's
   free minutes last and the account's billing allows it, and otherwise on
   a self-hosted runner.
3. **The choice is a setting, not an edit.** `docs.yml` reads the
   repository variable `CI_RUNS_ON` (Settings, Secrets and variables,
   Actions, Variables). Unset, the job runs on `ubuntu-latest`. Set, it is
   the runner's labels as JSON, for example `["self-hosted", "linux"]`.
   Only the owner changes repository settings.

| Repository | Runner | `CI_RUNS_ON` |
|---|---|---|
| Public (the kit itself) | Hosted | Unset |
| Private, light checks, minutes left | Hosted | Unset |
| Private, heavy checks or no minutes | Self-hosted | `["self-hosted", "linux"]` |

## One machine, several repositories

1. **On a personal account**, a self-hosted runner belongs to one
   repository. One machine can still serve several: install one runner
   instance per repository, each in its own folder and running as its own
   service. Give them all the same labels, so every project sets the same
   `CI_RUNS_ON`.
2. **In an organisation**, one runner can be shared by its repositories,
   which gives one queue for all of them. This needs the repositories moved
   into the organisation, which changes their addresses.
3. Each runner instance takes one job at a time, but instances on the same
   machine share it. Two projects' runs at the same moment slow each
   other; heavy suites keep the turn-taking rules of `docs/process.md`
   ("Merge order") for each runner.
4. The machine needs only `bash` and `git`: the job installs Python
   (`setup-python`) and Node.js (`setup-node`, for `npx` and the Markdown
   lint) itself, so a runner's machine without them still works.
5. A new push to a pull request cancels the older run of the same
   workflow, so a runner never works on a commit nobody will merge. Runs on
   `main` always finish.
6. Restarting a runner's service, its container engine or the machine
   cancels the job it is running: warn the owner first and wait for the job
   to end when possible (`docs/coordinator.md`, section 6).
7. **A Python job installs into a venv of its own**, made after
   `setup-python`, without system site-packages, never into the
   `setup-python` install itself. On a self-hosted runner that install is
   shared by every job of every branch: a package one branch adds stays
   there and changes the checks of the others (a type checker turned red
   on pull requests that did not touch the code). `docs.yml` makes it in
   the runner's temporary folder, outside the checkout, so the document
   checks and the Markdown lint never read its files.
8. **Every job has a time limit**, `timeout-minutes` read from the
   repository variable `CI_TIMEOUT_MINUTES`, 20 when unset. A job that
   hangs on a self-hosted runner otherwise holds it for every pull
   request until GitHub's own limit of several hours. A project with a
   longer suite sets the variable instead of editing the workflow.
9. **CI settings follow the runner.** A setting that depends on the
   machine's size (parallel processes, memory, a time limit) reads the
   kind of runner the job is on (`RUNNER_ENVIRONMENT`, `self-hosted` or
   `github-hosted`) and the machine (`nproc`), with its own value per kind
   of runner; never one number for both. Pull requests from dependency
   updates and from forks run on the hosted runner even when the project
   uses a self-hosted one, so a number tuned on the project's own machine
   turns them red. A pull request that changes such a setting says in its
   description what it does on the hosted runner too. For example, a small
   script can print the test process count: the project's own value on its
   runner, one per CPU on the hosted one.

## Assumptions

Dated 2026-11-25, from GitHub Docs ("About billing for GitHub Actions",
"About self-hosted runners"), not re-checked against the current pages:

1. Hosted runners are free for public repositories; private repositories
   get a monthly allowance of minutes that depends on the plan.
2. A failed payment or a spending limit can stop hosted jobs before they
   start, even within the allowance: the job fails in seconds with no step
   run.
3. On a personal account, self-hosted runners are added per repository;
   runners shared across repositories need an organisation.
