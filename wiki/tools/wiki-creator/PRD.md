# Tool PRD: wiki-creator

Purpose: define user-facing requirements for `wiki-creator`, the generator that
turns the checked-in `wiki/` product tree into a navigable GitHub Pages site for
the FROG clean rebuild.

Status: requirements draft. The full polished generator and final dashboards are
out of scope for issue 08; this PRD seeds the user-facing contract that later
issues implement and refine.

## Users And Use Cases

| User | Use Case |
| --- | --- |
| Workshop agent | Regenerate the project wiki locally to preview spec/issue/report changes before opening a PR. |
| Human reviewer | Browse the published specs, BKMs, issue outline, and reports as a navigable site instead of raw Markdown. |
| CI (hosted) | Build the site from `wiki/` content and publish it to GitHub Pages on `main`. |
| Future tooling | Surface generated statistics and reports inside the same navigation shell. |

## Problem Statement

The repository already stores all specs, BKMs, the issue plan, skills, and the
agent contract as Markdown under `wiki/`, `.agents/skills/`, and `AGENTS.md`.
Readers currently navigate raw files. The project needs a reproducible way to
render that checked-in content as a single browsable site so specs, issues,
reports, and statistics are discoverable without leaving GitHub Pages, while the
Markdown sources remain the single source of truth.

## Goals

- Render the checked-in `wiki/` tree (plus named `.agents/skills/` and
  `AGENTS.md` content) into a navigable site.
- Keep `docs/index.html` as the single checked-in Pages entrypoint and treat all
  other site output as regenerable build artifacts.
- Provide a top bar and sidebar so readers can move between project, RTL, DV, SW,
  FPGA, DevOps, tools, and issue areas.
- Run the same generation locally for preview and in hosted CI for publication.
- Fail loudly and actionably on broken inputs so a stale or invalid site is never
  published.

## Non-Goals

- A fully polished, themed wiki generator implementation (later issue).
- Final generated dashboards and statistics visualizations (later issue).
- Editing or owning spec content; the generator only renders existing sources.
- Hosting anything that requires a self-hosted runner, license, or board.

## Workflows

| Workflow | Expected Behavior |
| --- | --- |
| Local preview | An agent runs the builder-owned wiki target and opens the generated site from the local output directory. |
| Dry run | The generator can report what it would produce, and which inputs fail validation, without writing the site. |
| CI publish | Hosted CI builds the site from `wiki/` and deploys it to GitHub Pages from `main`. |
| Failure triage | On bad input the generator prints the failing file/link/id and a recovery hint, and returns a nonzero exit code. |

## Acceptance Criteria

- [ ] The input tree is defined as `wiki/` (never `wiki/workshop/`) plus the named
  `.agents/skills/` and `AGENTS.md` content.
- [ ] `docs/index.html` is defined as the only checked-in Pages HTML entrypoint;
  all other Pages output is defined as generated build artifacts.
- [ ] Top bar and sidebar navigation roots are defined.
- [ ] Local-preview and CI-publish use cases are defined.
- [ ] Generator failure modes are defined for missing input, broken links,
  duplicate page ids, malformed Markdown, and unexpected generated-output paths.
- [ ] The technical contract lives in `wiki/tools/wiki-creator/specs.md` and the
  CLI follows the generic tool UX contract in `wiki/tools/BKM-tools.md`.

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| Markdown rendering engine and theming approach. | Tools | Deferred to the implementation issue. |
| Whether statistics/reports are embedded pages or linked artifacts. | Tools/DevOps | Deferred to the statistics/dashboard issues. |
