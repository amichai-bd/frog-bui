# Tool PRD: frog-build

## Purpose

`frog-build` is the single friendly and automation-safe command surface for
common FROG build, simulation, regression, lint/static, FPGA, and statistics
requests. It resolves human intent to the existing Python builder; it does not
own a second backend.

## Goals

- Make common IP/test, regression, lint, FPGA, and statistics selectors easy to
  discover and type.
- Give build-only software and each FPGA artifact/update path a plain-language
  friendly form while preserving all existing direct actions and legacy flags.
- Put the human outcome, target/selector, hardware-touch state, selected
  artifact, next action, and current detailed evidence before implementation
  detail in normal text output.
- Let users print the exact resolved Python builder command before running it.
- Give unsupported selectors and combinations deterministic, actionable errors.
- Preserve direct Python builder actions as the preferred agent/CI contract.
- Make programming select only authenticated builder-owned artifacts and fail
  closed on ambiguous hardware or incomplete vendor success evidence.

## Non-Goals

- Reintroducing the legacy buildsim implementation.
- Calling Quartus, Questa, GCC, programming tools, or hardware directly.
- Claiming that an FPGA flow executed merely because its friendly selector or
  direct builder dry-run resolved successfully.
- Creating separate Quartus or statistics entrypoints outside the builder.

## User Needs

| User Need | Product Requirement |
| --- | --- |
| Run a named simulation | Map `-ip` plus `-test` to one declared builder action. |
| Run a regression | Map `-regress` and optional `-label` to the builder regression action. |
| Run static checks | Map `-lint rtl` or `-lint dv` to the owning compile/static action. |
| Select an FPGA flow | Map synth/full/reload/program plus an explicit image to a builder-owned FPGA action. |
| Build software only | Map a friendly software-image request plus selector to `-software_image` without Quartus, SOF creation, or hardware access. |
| Understand `-test` | Accept clearer `-selector` spelling for FPGA/software images while keeping `-test` backward-compatible. |
| Program safely | Accept no arbitrary SOF path; authenticate the target full/reload artifact and any explicit fitted-base identity, select one USB-Blaster, and require strict Quartus configuration proof. |
| Collect statistics | Map `-stats` to the builder statistics action. |
| Inspect safely | `-dry_run` reports `PLANNED`, prints the resolved command, and performs no selected action or write. |
| Consume safely | Keep canonical `-json` reports compatible for CI, tests, and scripts while normal text remains concise. |

The detailed mapping and failure contract live in
`wiki/tools/frog-build/specs.md`.
