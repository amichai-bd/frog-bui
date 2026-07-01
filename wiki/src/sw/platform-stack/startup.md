# Startup Code

Purpose: scaffold startup and reset-entry software behavior, including `crt0.S`.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Overview | What this file should describe. |
| Scope | What belongs here and what does not. |
| Interfaces or artifacts | Commands, files, signals, APIs, or generated outputs. |
| Behavior or methodology | Expected behavior, rules, or workflow. |
| Validation | How the filled content should be checked. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| Reset entry | Seeded | `_start` in `src/sw/runtime/crt0.S` is the early reset entry and hands off to `main`. |
| Stack top | Seeded | `__stack_top` comes from the linker script at the top of DMEM. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| Data/BSS initialization | Later SW issue | The current smoke path does not require initialized data copying or BSS zeroing. |
