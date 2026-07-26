# Tool Specification: wiki-creator

## TLDR

This page defines the technical contract for `wiki-creator`, the generator that renders the checked-in `wiki/` product tree into the GitHub Pages site. This spec implements the user requirements in `wiki/tools/wiki-creator/PRD.md` and follows the generic tool UX contract in `wiki/tools/BKM-tools.md`.

This is a technical-specification page: it turns the paired PRD into flags, inputs, outputs, errors, artifacts, and validation expectations.

Purpose: define the technical contract for `wiki-creator`, the generator that
renders the checked-in `wiki/` product tree into the GitHub Pages site. This
spec implements the user requirements in `wiki/tools/wiki-creator/PRD.md` and
follows the generic tool UX contract in `wiki/tools/BKM-tools.md`.

Status: one-off hardened implementation draft. Issue 08 seeded the input tree,
output behavior, navigation roots, failure modes, and first generator slice;
issue 64 hardens the hosted CI and Pages path now as a documented exception.
This polish slice adds the README-backed landing page, scoped sidebar
navigation, theme toggle, GitHub repository action, and first-class
`AGENTS.md` navigation. Final dashboards remain deferred to later ordered
issues.

## Scope

This spec owns the wiki generator's inputs, generated output layout, navigation
contract, CLI behavior, and failure modes. It does not own spec content itself,
the Pages workflow runner policy (`wiki/devops/gh-ci-and-runner.md`), or the
final statistics/dashboard payloads.

Wiki generation is a builder-owned action, not a standalone human-entrypoint
tool family (see `wiki/tools/BKM-tools.md`). The generator is invoked through the
Python builder / repo-local wrappers; implementation lives under
`tools/wiki_creator/`.

## Input Tree

The generator input is the checked-in `wiki/` tree (never `wiki/workshop/`) plus
the repository `README.md` landing source and named agent-contract content.
Generated top-level navigation roots are the direct directories under `wiki/`:

| Input Root | Role In Site |
| --- | --- |
| `README.md` | Generated home page / project landing content. |
| `wiki/project/` | Project PRD, BKM, architecture, and root layout. |
| `wiki/src/` | Source-area docs, with RTL, DV, SW, and FPGA as sidebar children. |
| `wiki/devops/` | GitHub, CI, runner, and builder specs. |
| `wiki/tools/` | Tool BKM and PRD/spec files. |
| `wiki/issues/` | Issue outline, capabilities contract, and issue BKM. |
| `.agents/skills/` | Repo-local skill `SKILL.md` files, rendered read-only but omitted from primary navigation. |
| `AGENTS.md` | Root agent contract, rendered read-only with first-class top-bar navigation. |

`.agents/skills/` and `AGENTS.md` are rendered or linked as read-only reference
content; the generator never rewrites them. `README.md` remains the landing
page, and `AGENTS.md` is the only other top-level repository file exposed as a
primary wiki tab unless a later issue adds more.

## Output Site Behavior

| Rule | Contract |
| --- | --- |
| No checked-in HTML output | Generated Pages HTML is not committed as a `docs/` source tree. |
| Generated output is artifact | Rendered pages, nav indexes, and assets are build artifacts, regenerable from inputs, and not committed unless a later issue changes policy. |
| Local output location | Local generation writes under an ignored `workdir/` location, not into tracked source. |
| Source of truth | Markdown under the input tree stays authoritative; the site is a derived view. The generated home page is derived from `README.md`. |
| GitHub Wiki role | The repository GitHub Wiki only points readers to the generated GitHub Pages site; it is not a source for generated content. |
| Reproducibility | The same inputs produce the same site; no hidden host-specific state. |
| Theme | The shell supports light and dark themes with local browser persistence. |
| Repository action | The shell exposes a direct link to the GitHub repository. |

## Navigation Contract

| Element | Requirement |
| --- | --- |
| Top bar | Provides the stable site title, direct `Human README` and `Agent README` tabs, and tabs for direct `wiki/` directories: DevOps, Issues, Project, Src, and Tools. |
| Landing | `index.html` renders repository `README.md` content. The site title links back to this landing page. |
| Agent contract | The root `AGENTS.md` page renders as the agent-facing counterpart to the human README and is accessible from the top bar. |
| Sidebar | Renders a directory-shaped tree scoped to the active top-level `wiki/` directory, visually indents child directories and pages under their parent directory, and expands only the active page path. |
| Page identity | Each generated page has a stable, unique page id derived from its input path. |
| Links | Internal cross-links between specs resolve to generated pages; external links are preserved. |

## CLI And Invocation Contract

Per `wiki/tools/BKM-tools.md`, the wiki target exposed through the builder/wrapper
must provide:

| Requirement | Behavior |
| --- | --- |
| Help | A help flag prints usage, the build action, and flags. |
| Structured output | A `-json`/`--json` mode reports inputs, generated outputs, and validation results for agents. |
| Dry-run | A `-dry_run`/`--dry-run` mode validates inputs and reports planned output without writing the site. |
| Exit codes | `0` success; `1` operational/validation failure; `2` usage error; stable across releases. |
| Deterministic errors | The same bad input yields the same actionable message. |

The default output is `workdir/wiki_site`. Other output paths are rejected unless
they stay under ignored `workdir/`, so generated HTML cannot accidentally become
checked-in source.

## Failure Modes

The generator must fail with a nonzero exit code and an actionable message
rather than publishing a broken or partial site:

| Failure Mode | Required Behavior |
| --- | --- |
| Missing input | Report the missing expected input root or file path and stop. |
| Broken link | Report the source page and the unresolved link target; fail the build. |
| Duplicate page id | Report the conflicting input paths that map to the same page id; fail the build. |
| Malformed Markdown | Report the file and the parse/render problem; fail the build. |
| Unexpected generated-output path | Report any output written outside the declared generated location and fail, protecting checked-in source. |

## Use Cases

| Use Case | Runner | Behavior |
| --- | --- | --- |
| Local preview | local / `runner:hosted` | Generate the site into the ignored local output and open it for review. |
| CI publish | `runner:hosted` | Build the site from `wiki/` on every `main` push and deploy to GitHub Pages; no local license, simulator, or board required. |

The Pages workflow and runner ownership are governed by
`wiki/devops/gh-ci-and-runner.md`; Pages generation and publication stay on
hosted runners and must not depend on hardware/licensed flows.

## Validation

| Check | Expected |
| --- | --- |
| Spec/PRD presence | `wiki/tools/wiki-creator/PRD.md` and this file exist and define input tree, output behavior, navigation, and failure modes. |
| Input-tree rule | Input is `README.md`, `wiki/`, and named `.agents/skills/` plus `AGENTS.md`, never `wiki/workshop/`. |
| Dry-run | Validates inputs and reports planned output without writing the site. |
| Local generation | `python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site` writes `index.html`, the `AGENTS.md` page, rendered wiki pages, `style.css`, `site.js`, and `.nojekyll`. |
| CI artifact check | Pull request CI generates `workdir/wiki_site` and checks that the landing page and representative rendered pages exist. |
| Failure modes | Missing inputs, broken internal links, duplicate page ids, and invalid output locations return a nonzero exit code with an actionable message. |

## Traceability

| Link | Path |
| --- | --- |
| User requirements | `wiki/tools/wiki-creator/PRD.md` |
| Tool philosophy / CLI contract | `wiki/tools/BKM-tools.md` |
| Pages runner/deployment policy | `wiki/devops/gh-ci-and-runner.md` |
| Wiki root contract | `wiki/project/BKM-project.md`, `wiki/project/root-layout.md` |
| Implementation home | `tools/wiki_creator/` |
| Issue | 08 — Create product wiki landing and `wiki-creator.py` requirements |
| One-off hardening | 64 — improve generated wiki CI and Pages rendering |
