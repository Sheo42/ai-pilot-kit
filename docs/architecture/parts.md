# Parts of the system

The parts of the system and the files that make each one, for the diagram
"Architecture touched" that every pull request carries
(`scripts/ci/touched.py`): it colours the parts the pull request changes,
so the owner sees at a glance what it touches. Kept by the architect, with
the software view: a new module, service or folder gets its row in the
pull request that creates it.

How to read and write the table:
1. **Part**: a short name, unique. Use the module names of the software
   view; one part per box worth showing, about 5 to 30 in all.
2. **Paths**: path globs in backticks, from the repository root. `*` stays
   inside one folder, `**` crosses folders, a trailing `/` means everything
   below. A file belongs to the part whose matching path is the longest,
   so `docs/architecture/**` wins over `docs/**`.
3. **Uses**: the parts this one calls or reads, comma-separated, or `—`.
   They are the arrows of the diagram.

CI checks the table (a part named twice, a part with no path, a "Uses"
naming no part). A changed file no part claims shows as a red box: add the
row rather than leave it.

The first rows below are those of every project made from the kit; the
architect adds the product's parts (for example `Web app` with
`` `web/**` `` using `API`, `API` with `` `api/**` `` using `Database`).

| Part | Paths | Uses |
|---|---|---|
| Team roles | `CLAUDE.md`, `.claude/**` | Process |
| Process | `docs/process.md`, `docs/coordinator.md`, `docs/team-mode.md`, `docs/team.md`, `docs/method/**`, `docs/templates/**`, `KIT_VERSION` | — |
| Requirements | `docs/requirements/**`, `docs/use-cases.md`, `docs/project-definition.md` | — |
| Architecture | `docs/architecture/**`, `docs/adr/**`, `docs/interfaces/**` | Requirements |
| Project records | `docs/**`, `*.md` | — |
| CI checks | `.github/**`, `scripts/ci/**`, `.markdownlint-cli2.jsonc`, `.gitignore` | Requirements |
