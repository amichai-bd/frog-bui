# Scoreboard

Purpose: scaffold the scoreboard contract for comparing expected and observed behavior.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Scoreboard role | What comparisons the scoreboard owns. |
| Inputs | Monitor transactions, reference-model outputs, tracker events, and test expectations. |
| Match policy | Exact, ordered, windowed, or committed-instruction comparison rules. |
| Mismatch reporting | Required debug context for failures. |
| End-of-test checks | Pending transactions, final state, and summary reporting. |

## CPU Scoreboard Policy

For CPU tests, the primary scoreboard policy is ordered committed-instruction
comparison.

| Comparison | Required Behavior |
| --- | --- |
| Stream alignment | The next RTL committed event is compared against the next reference-model expected event. |
| Instruction identity | PC and instruction must match unless the spec explicitly allows a trap/redirect case. |
| Register effects | Write enable, destination register, and write data must match architectural expectations. |
| Memory effects | Store data, byte enables, load results, and MMIO-visible effects are checked when observable. |
| End of test | No expected or actual committed events should remain unconsumed unless the test documents an early halt/timeout. |

Mismatch messages should include issue-relevant debug context: test name, commit
index, PC, instruction, expected event, actual event, and the first mismatching
field. The scoreboard should not fail only because the pipeline used different
internal bubbles, stalls, or forwarding timing.
