# Tool PRD: wiki-creator

Purpose: define user-facing requirements for `wiki-creator`, the generator that
turns the checked-in `wiki/` product tree into a navigable GitHub Pages site for
the FROG clean rebuild.

Status: one-off hardened implementation draft. Issue 08 seeded the user-facing
contract and first generator slice; issue 64 hardens the hosted CI and Pages
path now as a documented exception while leaving the later ordered wiki issues
open for full maturity and polish. The current polish slice makes the generated
home page render from the repository `README.md` so the project landing content
has a single source of truth, while issue 76 adds a first-class `AGENTS.md`
navigation tab for the agent-facing contract.

## Users And Use Cases

| User | Use Case |
| --- | --- |
| Workshop agent | Regenerate the project wiki locally to preview spec/issue/report changes before opening a PR. |
| Human reviewer | Browse the published specs, BKMs, issue outline, and reports as a navigable site instead of raw Markdown. |
| CI (hosted) | Build the site from `wiki/` content on PRs and publish it to GitHub Pages on every `main` push. |
| Future tooling | Surface generated statistics and reports inside the same navigation shell. |

## Problem Statement

The repository already stores all specs, BKMs, the issue plan, skills, and the
agent contract as Markdown under `wiki/`, `.agents/skills/`, and `AGENTS.md`.
Readers currently navigate raw files. The project needs a reproducible way to
render that checked-in content as a single browsable site so specs, issues,
reports, and statistics are discoverable without leaving GitHub Pages, while the
Markdown sources remain the single source of truth.

The repository's GitHub Wiki is not a second documentation source. It is a
pointer to the generated GitHub Pages site at
`https://amichai-bd.github.io/frog-bui/`.

## Goals

- Render the checked-in `wiki/` tree (plus named `.agents/skills/` and
  `AGENTS.md` content) into a navigable site.
- Keep generated Pages HTML out of source control; local output belongs under
  ignored `workdir/` and CI publishes the generated artifact.
- Treat the GitHub repository Wiki as a pointer to the generated Pages site, not
  as an editable parallel wiki.
- Provide a top bar whose tabs are the direct directories under `wiki/`.
- Provide first-class top-bar access to the human `README.md` view and the
  agent-facing `AGENTS.md` view.
- Provide a sidebar scoped to the active top-level wiki directory so readers are
  not forced through the entire repository tree on every page.
- Render the project landing page from the repository `README.md`.
- Render the root `AGENTS.md` page as a serious, easily accessible agent
  counterpart to the human landing page.
- Provide light/dark theme switching and a direct link back to the GitHub
  repository from the generated site shell.
- Run the same generation locally for preview and in hosted CI for publication.
- Validate internal Markdown links and duplicate page identities before a broken
  site is published.
- Fail loudly and actionably on broken inputs so a stale or invalid site is never
  published.

## Non-Goals

- A fully polished wiki presentation layer (later issue).
- Final generated dashboards and statistics visualizations (later issue).
- Editing or owning spec content; the generator only renders existing sources.
- Hosting anything that requires a self-hosted runner, license, or board.

## Workflows

| Workflow | Expected Behavior |
| --- | --- |
| Local preview | An agent runs the builder-owned wiki target and opens the generated site from the local output directory. |
| Dry run | The generator can report what it would produce, and which inputs fail validation, without writing the site. |
| CI publish | Hosted CI builds the site from `wiki/` and deploys it to GitHub Pages on every `main` push. |
| Failure triage | On bad input the generator prints the failing file/link/id and a recovery hint, and returns a nonzero exit code. |

## Acceptance Criteria

- [ ] The input tree is defined as `wiki/` (never `wiki/workshop/`) plus the named
  `.agents/skills/` and `AGENTS.md` content.
- [ ] Generated Pages HTML is defined as an artifact, not a checked-in `docs/`
  source tree.
- [ ] Top bar and sidebar navigation roots are defined.
- [ ] Top bar tabs expose `README.md`, `AGENTS.md`, and the direct directories
  under `wiki/`.
- [ ] Sidebar navigation reflects the active top-level wiki directory shape.
- [ ] The generated landing page renders from `README.md`.
- [ ] The generated agent-contract page renders from root `AGENTS.md` without
  replacing the `README.md` landing page.
- [ ] The generated shell exposes light/dark theme switching and a GitHub
  repository link.
- [ ] CI builds the generated wiki artifact on pull requests and deploys it on
  every merge to `main`.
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
