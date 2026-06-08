# Reference Model

Purpose: scaffold the architectural reference model contract used by the DV environment.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Model role | What behavior the reference model predicts. |
| Abstraction level | Architectural state only, not private RTL microarchitecture. |
| Inputs | Retired instructions, memory events, traps, and other architectural observations. |
| Outputs | Expected PC, register writes, memory-visible effects, and trap state. |
| Limitations | What the model intentionally does not check. |

## CPU Commit-Stream Contract

The CPU reference model is stepped by committed instructions, not by every RTL
pipeline cycle. A committed instruction is one the RTL retirement tracker says
completed and was not killed by speculation, flush, trap redirect before commit,
reset, debug hold, or pipeline squash.

| Contract Item | Required Behavior |
| --- | --- |
| Input stream | Consume the same PC/instruction stream that the RTL marks as committed. |
| Architectural state | Maintain expected register file, PC, CSR/trap state as implemented, and memory-visible effects. |
| Memory effects | Predict load/store results, byte-lane behavior, and MMIO-visible writes at the commit boundary. |
| Output event | Emit one expected commit event for each actual committed instruction. |
| Non-goal | Do not model private pipeline timing, speculation, bubbles, stalls, or internal forwarding cycle by cycle. |

The model should be strong enough that most CPU bugs are caught by comparing
the committed instruction stream and its architectural effects, while still
allowing RTL microarchitecture to change.
