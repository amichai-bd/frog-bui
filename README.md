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
6. Create one branch for that issue; create a worktree only if the issue or
   human operator explicitly requires it.
7. Use AI to help read the issue, update specs/source/tests, and run validation.
8. Open a PR, wait for CI/review, merge, add the closure comment, close the
   issue with `state:closed`, and only then move to the next issue unless a
   documented human-approved exception exists.

The canonical workflow and copyable issue checklist live in
`wiki/issues/BKM-issues.md`.

## Scaffold And Hints

The repository includes a checked-in `wiki/` scaffold with the final directory
shape expected by the imported issues. It also includes RTL reference hints:

- `wiki/README.md` lists the spec tree.
- `wiki/src/rtl/reference/rv-pkg-reference.md` captures the mature CPU package
  contract.
- `wiki/src/rtl/reference/module-interface-map.md` lists mature module
  interfaces for CPU, memory, VGA, UART, PS2, and FPGA wrapper modules.
- `wiki/src/rtl/reference/sequential-macros-reference.md` captures the RTL
  macro style.

Use these as review and implementation hints. The issues still own the actual
work, validation, and spec evolution.

## Initial Automation

This repo starts with intentionally small automation:

- `.github/workflows/ci.yml` runs a minimal bootstrap check on a GitHub-hosted
  Ubuntu runner.
- `.github/workflows/pages.yml` deploys the placeholder `docs/` page with
  GitHub Pages.
- Later workshop issues should expand CI from this seed into the real build,
  simulation, docs, stats, and FPGA validation flow.

## Pages

The initial Pages site is only a placeholder. As the project matures, the site
should become the human-facing workshop/wiki surface for specs, issues, reports,
and progress.
