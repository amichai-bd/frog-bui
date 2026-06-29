---
name: python-builder-ci
description: >-
  Bootstrap and extend the Python builder, CI checks, and validation wrappers.
  Use when an issue touches tools/build, tools/ci_check, cfg/ci, or hosted CI
  bootstrap behavior.
---

# Python Builder And CI

## When To Use

- An issue introduces or extends the Python builder project.
- CI needs bootstrap checks, policy validation, or artifact publication hooks.
- A new command must be callable by agents with stable CLI behavior.

## Governing BKMs And Specs

Read before editing covered paths (`tools/build/`, `tools/ci_check/`, `cfg/ci/`,
`.github/workflows/`):

- `wiki/devops/BKM-gh.md` — CI, runner, PR, and closure policy.
- `wiki/devops/gh-ci-and-runner.md` — hosted/self-hosted CI technical contract.
- `wiki/tools/BKM-tools.md` — tool philosophy and CLI/UX expectations.

## Rules

1. Keep the CLI as the primary automation contract.
2. Put builder implementation under `tools/build/` and policy checks under
   `tools/ci_check/`.
3. Read configuration from `cfg/` instead of hard-coding host-specific paths.
4. Expose clear errors, exit codes, and optional JSON output for agents.
5. Route Quartus synthesis, full compile, MIF reload, programming, and
   statistics through builder-owned flows rather than standalone vendor
   entrypoints.

## CI Expectations

- Hosted GitHub Actions remain the default for normal checks.
- Self-hosted runners are reserved for licensed, hardware, or board flows.
- Failing checks must point to the broken command or policy.

## Conflict Handling

If this skill, the governing BKMs, and the issue disagree, update them together
in the same PR or record the conflict as a blocker on the issue.

## Output Expectations

- Tool or CI behavior changes update the relevant `wiki/devops/` or
  `wiki/tools/` specs in the same PR.
