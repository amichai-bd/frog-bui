# Startup Code

Purpose: define reset-entry software behavior.

## Seed Contract

| Area | Contract |
| --- | --- |
| Reset entry | `_start` in `src/sw/runtime/crt0.S` is the early reset entry and hands off to `main`. |
| Stack top | `__stack_top` comes from the linker script at the top of DMEM. |
| Data/BSS | Full initialized-data copying and BSS zeroing are deferred until a program requires them. |

Startup code must stay freestanding and must not assume host OS services.
