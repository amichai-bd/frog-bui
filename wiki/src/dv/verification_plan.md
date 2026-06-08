# Verification Plan

Purpose: define the project verification plan and closure strategy.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Overview | What this file should describe. |
| Scope | What belongs here and what does not. |
| Interfaces or artifacts | Commands, files, signals, APIs, or generated outputs. |
| Behavior or methodology | Expected behavior, rules, or workflow. |
| Validation | How the filled content should be checked. |

## CPU Verification Backbone

The CPU verification backbone is committed-instruction comparison against a
strong RV32I reference model. General UVM-like TB structure is useful for
organization, but CPU correctness closure depends on this specific flow:

1. RTL tracks instructions that actually commit.
2. Killed, speculative, flushed, reset, or debug-held instructions do not enter
   the committed stream.
3. The reference model executes the same committed instruction stream at the
   architectural level.
4. The scoreboard compares PC, instruction, register writeback, memory/MMIO
   effects, trap/exception state, and end-of-test state.

Focused component tests can check lower-level protocols, and assertions can
check internal pipeline invariants. CPU architectural tests should use the
committed-instruction reference path whenever the required model support exists.

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| CPU reference model | Required | CPU architectural tests should converge on committed-instruction comparison. |
| Generic TB structure | Required | Keep env/driver/monitor/scoreboard roles clear without requiring UVM. |
| Cycle-by-cycle CPU matching | Rejected | Use assertions for internal invariants; do not make the reference model pipeline-timing dependent. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| TBD | TBD | TBD |
