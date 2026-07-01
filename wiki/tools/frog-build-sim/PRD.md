# Tool PRD: frog-build-sim

## TLDR

This page is about Tool PRD: frog-build-sim. This page define user-facing requirements for the `frog-build-sim` frontend.

This is a product-requirements page: it explains user goals and acceptance intent before the technical spec turns those goals into interfaces and commands.


Purpose: define user-facing requirements for the `frog-build-sim` frontend.

`frog-build-sim` is a friendly command surface for common build, simulation,
regression, FPGA, and stats requests. It does not own those flows; it resolves
user intent to repo-local Python builder actions.

## Goals

- Make common simulation, regression, lint/static, FPGA, and stats commands easy
  to type.
- Print clear errors for unsupported combinations.
- Preserve the builder as the automation contract.

## Non-Goals

- Reintroducing the legacy buildsim backend.
- Calling Quartus, Questa, GCC, or other vendor/toolchain binaries directly.
- Creating independent Quartus or stats entrypoints outside the builder.

## User Needs

| User Need | Required Direction |
| --- | --- |
| Run a named simulation test | Map friendly IP/test flags to the corresponding builder simulation action. |
| Run a regression level | Map the regression selector to the corresponding builder regression suite. |
| Run lint/static checks | Map lint selectors to documented builder/static-check actions. |
| Run FPGA synth/full/reload/program | Map FPGA selector plus image selector to declared builder FPGA actions. |
| Get project stats | Map stats selectors to builder-owned stats/report actions. |
