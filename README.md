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
4. Create a branch for that issue.
5. Use AI to help read the issue, update specs/source/tests, and run validation.
6. Open a PR, wait for CI/review, merge, comment on the issue, and close it.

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
