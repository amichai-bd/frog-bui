# Retirement Tracker

Purpose: scaffold the retired-instruction tracking contract for CPU verification.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Tracker role | What architectural retirement events are captured. |
| Event fields | PC, instruction, register writeback, memory effects, trap state, and status. |
| Compare point | Why checks happen at retirement instead of every internal cycle. |
| Golden traces | How expected traces may be represented or generated. |
| Debug usage | How tracker output supports mismatch triage. |

## CPU Committed-Instruction Rule

The retirement tracker is the RTL-to-DV contract for CPU architectural checking.
It must emit an event only when an instruction is committed. It must not emit
events for bubbles, reset cycles, speculative instructions, flushed branch-path
instructions, debug-held instructions, or instructions killed before their
architectural side effects are valid.

| Event Field | Required Meaning |
| --- | --- |
| Commit valid | One event is available for one non-speculative completed instruction. |
| PC | Address of the committed instruction. |
| Instruction | The exact instruction word that committed. |
| Register writeback | Destination, write enable, and data after architectural writeback rules. |
| Memory/MMIO effect | Load/store side effect or observed data when relevant for the implemented subset. |
| Trap/exception | Architectural trap state for instructions that commit as traps or exceptions. |

This event stream is what the reference model and scoreboard consume. The
tracker should make mismatch triage possible by preserving enough context to
identify the committed instruction that diverged.
