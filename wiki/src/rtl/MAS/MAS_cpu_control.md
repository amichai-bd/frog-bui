# Module Architecture Specification: CPU Control

Purpose: scaffold the grouped CPU control architecture contract for decode control, pipeline steering, hazards, stalls, flushes, traps, and CSR/control decisions.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Control role | What decisions are owned by CPU control rather than datapath modules. |
| Control decode | Instruction classification, ALU/load/store/branch/writeback control, and illegal detection. |
| Pipeline steering | Valid, stall, flush, kill, branch redirect, and trap redirect behavior. |
| Hazard handling | Data, control, memory, CSR, and structural hazard policy. |
| Interface to datapath | Control records, stage enables, mux selects, and retirement qualification. |
| Verification hooks | Directed tests, scoreboard expectations, trace fields, and negative/illegal tests. |

## Commit Qualification Contract

The control MAS should define exactly when an instruction is allowed to retire.

| Contract Item | Placeholder Notes |
| --- | --- |
| Valid propagation | How valid bits move through the CPU pipeline. |
| Flush and kill | Which branch, jump, trap, reset, or debug conditions kill speculative work. |
| Stall behavior | How stalls hold pipeline state without creating duplicate retire events. |
| Trap behavior | Whether the faulting instruction commits as a trap event and how the next PC/CSR state is reported. |
| Retire enable | The final condition that qualifies the committed event consumed by DV. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |
