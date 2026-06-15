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

## Output Expectations

- Tool or CI behavior changes update the relevant `wiki/devops/` or
  `wiki/tools/` specs in the same PR.
