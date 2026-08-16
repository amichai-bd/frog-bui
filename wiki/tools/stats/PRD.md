# Tool PRD: CI Statistics

## Purpose

Give reviewers and agents one downloadable CI artifact that says what builder
checks were selected, which completed or failed, which runner class owns each
check, and where detailed reports and logs live.

## User Outcomes

- A reviewer can open one Markdown summary without reading the workflow log.
- Automation can consume the equivalent versioned JSON report.
- A failed or incomplete workflow preserves actionable report and triage paths.
- Hosted regression dry-runs remain visibly planned; they are never presented
  as real ModelSim execution.
- Contract-only checks remain visibly validated; they never inflate real
  execution or pass totals.

## Scope

Issue #20 covers compile/test/regression counts and paths. Pages dashboards,
coverage polish, Quartus/synthesis statistics, FPGA reports, and simulator
execution scheduling remain outside this tool.
