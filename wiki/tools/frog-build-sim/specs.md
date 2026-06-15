# Tool Specification: frog-build-sim

Purpose: define technical behavior and interfaces for the `frog-build-sim` tool.

## Required Mapping Direction

`frog-build-sim` validates friendly flags, prints or runs the resolved builder
command, and fails clearly for unsupported combinations. The implementation must
not contain synthesis, simulation, programming, or stats backend logic.

| Friendly Form | Builder-Owned Result |
| --- | --- |
| `frog-build-sim -ip frog_cpu -test <name> -tag <tag>` | Documented builder simulation action for the mapped test. |
| `frog-build-sim -ip frog_cpu -regress <level> -tag <tag>` | Documented builder regression action for the mapped suite. |
| `frog-build-sim -ip frog_cpu -lint -tag <tag>` | Documented RTL/DV/static builder checks. |
| `frog-build-sim -ip frog_cpu -fpga synth -test c-smoke` | Documented builder FPGA synthesis action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga full -test fpga-demo` | Documented builder FPGA full-compile action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga reload -test fpga-demo` | Documented builder FPGA MIF-reload action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga program -test fpga-demo` | Documented builder FPGA programming action for the selected image. |
| `frog-build-sim -ip frog_cpu -stats` | Documented builder stats/report action. |

Unsupported flags must fail before touching hardware or generated artifacts.
Dry-run/print-command behavior should expose the resolved builder command.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Scope | Behavior this spec owns. |
| Inputs and outputs | Interfaces, files, commands, signals, or artifacts. |
| Behavior | Required observable behavior. |
| Error handling | Failures, diagnostics, and unsupported cases. |
| Validation | Tests, checks, or review evidence. |
| Traceability | Related issues, BKMs, and implementation paths. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| TBD | TBD | TBD |
