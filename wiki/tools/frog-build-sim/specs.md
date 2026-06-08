# Tool Specification: frog-build-sim

Purpose: define technical behavior and interfaces for the `frog-build-sim` tool.

## Required Mapping Direction

`frog-build-sim` validates friendly flags, prints or runs the resolved Bazel
command, and fails clearly for unsupported combinations. The implementation must
not contain synthesis, simulation, programming, or stats backend logic.

| Friendly Form | Bazel-Owned Result |
| --- | --- |
| `frog-build-sim -ip frog_cpu -test <name> -tag <tag>` | `frog-bazel test //src/dv/rv_cpu:<mapped-name>_test` or the documented mapped label. |
| `frog-build-sim -ip frog_cpu -regress <level> -tag <tag>` | `frog-bazel test //src/dv/rv_cpu:<level>_test` or the documented mapped suite. |
| `frog-build-sim -ip frog_cpu -lint -tag <tag>` | Documented RTL/DV/static Bazel checks. |
| `frog-build-sim -ip frog_cpu -fpga synth -test c-smoke` | `frog-bazel build //src/fpga/rv_cpu/de10_lite:quartus_synth_c_smoke`. |
| `frog-build-sim -ip frog_cpu -fpga full -test fpga-demo` | `frog-bazel build //src/fpga/rv_cpu/de10_lite:quartus_fpga_fpga_demo`. |
| `frog-build-sim -ip frog_cpu -fpga reload -test fpga-demo` | `frog-bazel build //src/fpga/rv_cpu/de10_lite:quartus_reload_fpga_demo`. |
| `frog-build-sim -ip frog_cpu -fpga program -test fpga-demo` | `frog-bazel run //src/fpga/rv_cpu/de10_lite:quartus_program_fpga_demo`. |
| `frog-build-sim -ip frog_cpu -stats` | Documented Bazel stats/report label. |

Unsupported flags must fail before touching hardware or generated artifacts.
Dry-run/print-command behavior should expose the resolved Bazel command.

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
