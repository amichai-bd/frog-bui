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
- `wiki/tools/frog-build/`, `wiki/tools/uart-cli/`, `wiki/tools/uart-gui/` —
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
6. Keep UART packet encoding/decoding independent of the serial backend so
   hosted tests and `--dry-run` never import or open hardware. Live UART access
   may lazily use the pinned dependency in `tools/uart_ctrl/requirements.txt`.
7. Use `load-image` for acknowledged UART debug-memory writes. Do not call it
   MIF reload: Quartus MIF reload is a separate builder-owned FPGA action.
8. Generated software-image manifest loading recognizes IMEM, DMEM, VGA text,
   and VGA font outputs in that order and validates each declared region.
   Preserve explicit `--imem`/`--dmem` as the two-region convenience path.
9. Keep friendly `frog-build -ip ...` forms as syntax mapping only: resolve to
   direct Python builder actions, make dry-run print-only, and never call
   simulator, FPGA, programming, or statistics backends independently.
   The program mapping must not accept an arbitrary SOF or invoke
   `quartus_pgm`; it resolves only to the builder-owned `-safe_program` action.
10. Statistics output may link to builder-owned regression summaries and logs,
    but must not duplicate or reinterpret the regression failure schema; retain
    the configured report paths and triage guidance unchanged.

## Conflict Handling

If this skill, `wiki/tools/BKM-tools.md`, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the tool's primary command (including `--help`, JSON, or dry-run paths)
  and record command and result.
- Run `python -m unittest tools.uart_ctrl.test_uart_ctrl -v` for UART CLI or
  protocol changes; live board access is not required for hosted validation.
- Update the tool PRD/spec in the same PR as the code change.


## Canonical Memory-Map Rule

Tools that need region metadata import `tools.build.memory_map`; they do not
parse `cfg/memory_map.yaml` independently. Generated image consumers require
the current schema/hash/region metadata before side effects. UART load-image is
still debug writes, not Quartus MIF reload.
