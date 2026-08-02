---
name: python-tool-coder
description: >-
  Build FROG human/AI-facing Python tools (UART CLI/GUI, wiki creator, stats).
  Use when an issue touches tools/ entrypoints other than the builder/CI, or
  the tool PRD/spec files.
---

# Python Tool Coder

## When To Use

- An issue creates or extends a tool under `tools/uart_ctrl/`,
  `tools/wiki_creator/`, `tools/stats/`, or a non-builder helper under
  `tools/fpga/`.
- A tool CLI, GUI, output format, or user-facing behavior changes.
- A tool PRD or technical spec changes.

For the builder, CI checks, and hosted bootstrap behavior under `tools/build/`
and `tools/ci_check/`, use the `python-builder-ci` skill instead.

## Governing BKMs And Specs

Read before editing covered paths:

- `wiki/tools/BKM-tools.md` — tool philosophy, PRD-vs-spec split, and UX/CLI
  expectations.
- `wiki/tools/frog-build-sim/`, `wiki/tools/uart-cli/`, `wiki/tools/uart-gui/` —
  the `PRD.md` (user intent) and `specs.md` (technical contract) for each tool.

## Rules

1. Keep a stable CLI as the primary automation contract; expose clear errors,
   exit codes, and optional JSON output for agents.
2. Provide a dry-run path where a tool performs side effects.
3. Read configuration from `cfg/` instead of hard-coding host-specific paths.
4. Keep user intent in `PRD.md` separate from the technical contract in
   `specs.md`; update both with behavior changes.
5. Statistics helpers normalize existing builder reports; they do not invoke
   simulator, synthesis, or board tools independently. Keep the builder action
   as the supported entrypoint and generated reports under `workdir/`.

## Conflict Handling

If this skill, `wiki/tools/BKM-tools.md`, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the tool's primary command (including `--help`, JSON, or dry-run paths)
  and record command and result.
- Update the tool PRD/spec in the same PR as the code change.
