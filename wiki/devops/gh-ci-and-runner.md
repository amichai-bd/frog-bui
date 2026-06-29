# GitHub CI And Runner Specification

Purpose: define the technical CI and runner contract that implements
`wiki/devops/BKM-gh.md`.

## Overview

Hosted CI is the default for portable checks. The first hosted target is the
Python builder bootstrap:

```text
python3 tools/build/frog_builder.py -bootstrap -tag ci
```

The bootstrap target runs only Python-standard-library checks and checked-in
configuration validation, so it is suitable for GitHub-hosted runners.

## Scope

This spec covers CI workflow entrypoints, runner classes, and artifact handling.
It does not define the detailed behavior of every builder target; those
contracts live in `wiki/devops/python-builder.md` and later discipline specs.

## Runner Classes

| Label | Use |
| --- | --- |
| `runner:hosted` | Portable checks that need no local license, FPGA board, or vendor install. |
| `runner:self-hosted` | Questa, Quartus, FPGA programming, board access, or other local licensed flows. |
| `runner:none` | Documentation or policy-only changes with no runtime validation. |

Self-hosted flows must be selected because of a concrete tool, license, or
hardware requirement, not because a hosted check is inconvenient.

## Interfaces And Artifacts

| Path or signal | Role |
| --- | --- |
| `.github/workflows/ci.yml` | Hosted bootstrap workflow. |
| `cfg/ci/` | Checked-in CI helper inputs and future selector files. |
| `tools/build/frog_builder.py` | Builder entrypoint used by CI. |
| `tools/ci_check/` | Bootstrap and policy checks called by the builder. |
| `workdir/` | Ignored local generated output root. |
| CI artifacts | Retained logs/reports when a workflow needs reviewer-visible output. |

Generated logs, MIFs, SOFs, simulator databases, Quartus output directories, and
builder scratch files are not source. CI may retain them as artifacts when they
help review a failure or result.

## Behavior

- PR and `main` push workflows run hosted bootstrap checks.
- Hosted checks must fail with deterministic command output and actionable
  remediation.
- Required-later tools may be reported as optional in hosted bootstrap checks.
- Licensed simulator, FPGA, programming, and board checks belong on
  `runner:self-hosted` once their builder targets exist.
- CI steps call repo-local builder wrappers or `tools/build/frog_builder.py`;
  they do not call vendor tools directly.

## Validation

| Command | Expected |
| --- | --- |
| `python tools/build/frog_builder.py -bootstrap -tag ci` | Hosted-safe bootstrap succeeds with required-now tools. |
| `python tools/build/frog_builder.py -bootstrap -tag ci -json` | JSON includes target, steps, host, and ok fields. |
| `python tools/build/frog_builder.py -list_targets` | Lists implemented hosted targets and planned later targets. |
