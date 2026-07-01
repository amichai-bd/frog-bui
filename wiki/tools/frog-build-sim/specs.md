# Tool Specification: frog-build-sim

## TLDR

This page is about Tool Specification: frog-build-sim. This page define technical behavior for the `frog-build-sim` frontend.

This is a technical-specification page: it turns the paired PRD into flags, inputs, outputs, errors, artifacts, and validation expectations.


Purpose: define technical behavior for the `frog-build-sim` frontend.

## Contract

`frog-build-sim` validates friendly flags, prints or runs the resolved builder
command, and fails before touching hardware or generated artifacts when a
combination is unsupported.

| Friendly Form | Builder-Owned Result |
| --- | --- |
| `frog-build-sim -ip frog_cpu -test <name> -tag <tag>` | Builder simulation action for the mapped test. |
| `frog-build-sim -ip frog_cpu -regress <level> -tag <tag>` | Builder regression action for the mapped suite. |
| `frog-build-sim -ip frog_cpu -lint -tag <tag>` | RTL/DV/static builder checks. |
| `frog-build-sim -ip frog_cpu -fpga synth -test c-smoke` | FPGA synthesis action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga full -test fpga-demo` | FPGA full-compile action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga reload -test fpga-demo` | FPGA MIF-reload action for the selected image. |
| `frog-build-sim -ip frog_cpu -fpga program -test fpga-demo` | FPGA programming action for the selected image. |
| `frog-build-sim -ip frog_cpu -stats` | Builder stats/report action. |

## Validation

The implementation should expose help, dry-run or print-command behavior, and
stable nonzero errors for unsupported selectors.
