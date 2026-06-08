# CPU DV Tests

Purpose: scaffold CPU-focused DV test intent for RV32I and platform behavior.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Instruction tests | Arithmetic, logic, branch, jump, load/store, hazards, and trap cases. |
| Architectural checks | Retired instruction, PC, register writeback, memory effects, and trap state. |
| Software-image tests | How C/assembly programs are used as CPU stimulus. |
| Reference model use | Which tests require comparison against the RV32I reference model. |
| Coverage goals | What CPU behavior each issue should add or strengthen. |

## Required CPU Check Style

CPU tests should be written so their architectural pass/fail value can be
checked through the committed-instruction stream. A test may include directed
stimulus, software-image setup, or component-specific assertions, but the main
CPU correctness signal should be:

| Check | Expected Source |
| --- | --- |
| Actual committed event | RTL retirement tracker event for a completed non-speculative instruction. |
| Expected event | RV32I reference model event for the same committed instruction. |
| Scoreboard match | Ordered comparison of PC, instruction, register writeback, memory/MMIO effects, and trap state. |
| Failure context | Test name, commit index, PC, instruction, expected fields, and actual fields. |

Early smoke tests may start with simpler checks while the model is being built,
but later CPU issues should strengthen tests by moving them onto the committed
reference-model path rather than adding only ad hoc end-state checks.
