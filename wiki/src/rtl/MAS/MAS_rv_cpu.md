# Module Architecture Specification: rv_cpu

Purpose: define the architecture skeleton for RTL module `rv_cpu`.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Module role | What the module owns and why it exists. |
| Public interface | Ports, parameters, typed records, and clock/reset behavior. |
| Architecture | Major blocks, state, pipeline stage ownership, and data/control flow. |
| Dependencies | Packages, macros, memories, submodules, and generated inputs. |
| Reset and error behavior | Required reset values, illegal conditions, and recovery expectations. |
| Verification hooks | Signals, traces, assertions, and tests that prove the module contract. |

## CPU Retire/Reference-Model Hook

`rv_cpu` is the integration boundary that exposes the committed-instruction
stream to DV. The filled MAS should define:

| Contract Item | Placeholder Notes |
| --- | --- |
| Retire event source | Which submodule/stage owns `retire_valid` and the retire record. |
| Commit qualification | How branch flush, trap redirect, reset, debug hold, and pipeline squash prevent speculative events from retiring. |
| Event fields | PC, instruction, register writeback, memory/MMIO effect, trap/exception state, and pass/fail status as implemented. |
| DV consumer | How the TB retirement tracker, RV32I reference model, and scoreboard consume the event. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| TBD | TBD | TBD |
