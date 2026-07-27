# frog-bui

`frog-bui` is the human-led FROG rebuild/workshop repository. A human drives the
work issue by issue, using AI assistance where useful, while the repository
gradually grows into the full FROG RISC-V CPU FPGA project.

The imported 50 issues are the roadmap. Start with issue 1, finish it through a
branch and PR, then move to issue 2. The issues are intentionally cross-
discipline: specs, RTL, DV, software, tools, CI, FPGA flow, and Pages improve
together instead of waiting for a waterfall handoff.

## Getting Started

1. Clone the repo.
2. Open the GitHub Issues tab.
3. Start with the lowest-numbered open issue.
4. Read `AGENTS.md`, `wiki/issues/BKM-issues.md`, and the referenced wiki/spec
   files for that issue.
5. Complete the Align step from `wiki/issues/BKM-issues.md`: confirm scope,
   dependencies, required BKMs/skills, and any conflict with current open work.
6. Create one branch for that issue.
7. Use AI to help read the issue, update specs/source/tests, and run validation.
8. Open a PR, wait for CI/review, merge, add the closure comment, and close the
   issue with `state:closed`. For issues labeled `ordered`, only then move to
   the next ordered issue unless a documented human-approved exception exists.

The canonical workflow and copyable issue checklist live in
`wiki/issues/BKM-issues.md`.

## Scaffold And RTL Guidance

The repository includes a checked-in `wiki/` scaffold with the final directory
shape expected by the imported issues:

- `wiki/README.md` lists the spec tree.
- `wiki/src/rtl/BKM-RTL.md` is the authoritative project-wide RTL coding and
  signal-naming convention.
- `wiki/src/rtl/HAS.md` owns high-level architecture and pipeline timing.
- `wiki/src/rtl/MAS/module-interface-ledger.md` maps live module ownership and
  interface status to the grouped MAS files.

External repositories are never design sources for the clean rebuild. An issue
may pin an exact external revision as style evidence, but current FROG specs and
source remain authoritative for logic, architecture, behavior, and comments.

## Initial Automation

This repo starts with intentionally small automation:

- `.github/workflows/ci.yml` runs a minimal bootstrap check on a GitHub-hosted
  Ubuntu runner.
- `.github/workflows/pages.yml` generates a static site from the checked-in
  `wiki/` tree and deploys that artifact with GitHub Pages.
- Later workshop issues should expand CI from this seed into the real build,
  simulation, docs, stats, and FPGA validation flow.

## Pages

The Pages site is generated from `wiki/`, `.agents/skills/`, and `AGENTS.md`.
The Pages workflow runs after every merge to `main`, so the public site stays
aligned with the checked-in Markdown source.
Local preview uses:

```text
python tools/build/frog_builder.py -wiki_generation -output workdir/wiki_site
```
