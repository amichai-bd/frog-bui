# FROG Wiki

## TLDR

This page is about FROG Wiki. This page concise entry point for the checked-in FROG product wiki.

This is a navigation and orientation page: skim it first when you need the map, then follow the links into the discipline-specific contracts.


Purpose: concise entry point for the checked-in FROG product wiki.

The wiki is source, not generated output. It should explain the contracts that
future issues and agents need to rebuild FROG without forcing readers through
placeholder pages. Prefer updating a parent BKM or existing spec before adding
a new leaf file.

## Start Here

| Path | Why Read It |
| --- | --- |
| `project/PRD.md` | Product goals, non-goals, and acceptance lens. |
| `project/dictionary.md` | Plain-language definitions of project terms and acronyms. |
| `project/system-architecture.md` | System structure and cross-discipline contracts. |
| `project/root-layout.md` | Canonical repository and wiki paths. |
| `issues/50-issue-outline.md` | Ordered rebuild plan. |
| `issues/final-project-capabilities.md` | End-state capability contract. |

## Areas

| Area | Canonical Content |
| --- | --- |
| `project/` | Product requirements, project methodology, architecture, and layout. |
| `issues/` | Issue lifecycle, ordered outline, issue template, and final capability target. |
| `devops/` | GitHub workflow, CI/runner policy, and Python builder contract. |
| `src/rtl/` | RTL BKM, HAS, MAS methodology, MAS files, and module ledger. |
| `src/dv/` | DV BKM, verification plan, and lightweight TB methodology. |
| `src/sw/` | Software platform BKM plus concrete software-image and program contracts. |
| `src/fpga/` | FPGA flow and board BKM. Add separate specs only when content is concrete. |
| `tools/` | Tool BKM plus PRD/spec pairs for implemented or planned tools. |

## Content Policy

- Keep BKMs general and concise; put detailed interface contracts in the
  relevant spec only when the detail is real.
- Do not keep placeholder files whose only content is "fill this later".
- Do not publish generated appendices or source mirrors in the wiki unless they
  are explicitly curated.
- Keep generated HTML under `workdir/` or CI Pages artifacts, never as checked-in
  source.
- The GitHub repository Wiki is pointer-only; this tree feeds the generated
  GitHub Pages site.
