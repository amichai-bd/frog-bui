# Tool PRD: frog-build-sim

Purpose: define user-facing requirements for the `frog-build-sim` tool.

## Reference Direction

`frog-build-sim` is the human-friendly build frontend. It should make common
commands easy to type, but it does not own build, simulation, regression, FPGA,
or statistics execution. Every supported command resolves to a Python builder
action and is executed through the repo-local builder path.

| User Need | Required Direction |
| --- | --- |
| Run a named simulation test | Map friendly IP/test flags to the corresponding builder simulation action. |
| Run a regression level | Map the regression selector to the corresponding builder regression suite. |
| Run lint/static checks | Map lint selectors to documented builder/static-check actions. |
| Run FPGA synth/full/reload/program | Map `-fpga synth/full/reload/program` plus image selector to declared builder FPGA actions. |
| Get project stats | Map stats selectors to builder-owned stats/report actions. |

Non-goals:

- Do not reintroduce the legacy buildsim backend.
- Do not call Quartus, Questa, GCC, or other vendor/toolchain binaries directly.
- Do not create independent Quartus user-entrypoint tools outside the builder.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Users and use cases | Who uses this and what they need to do. |
| Problem statement | Why this product/tool/system exists. |
| Goals | User-facing outcomes. |
| Non-goals | Explicit scope boundaries. |
| Workflows | Expected user or agent workflows. |
| Acceptance criteria | How the PRD is satisfied. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| TBD | TBD | TBD |
