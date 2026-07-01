# Workshop Software Programs

Purpose: define the software programs, demos, tests, reusable libraries, and future runtime pieces created by the workshop.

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
| `c-smoke` | Seeded | Minimal freestanding C program writes `frog_smoke_signature = 0x46524f47`; currently used to validate builder/DV/SW wiring. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| Program pass/fail ABI | Later SW/DV issue | Later tests should define halt, signature, MMIO, or console pass/fail conventions. |
