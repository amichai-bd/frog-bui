# Program Integration

Purpose: define one reusable software platform-stack area.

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
| Selector naming | Seeded | Software-image tests use stable selectors; the first selector is `c-smoke`. |
| Builder entrypoint | Seeded | Use `python tools/build/frog_builder.py -software_image -selector c-smoke` for software-image wiring. |
| DV entrypoint | Seeded | Use `python tools/build/frog_builder.py -software_image_sim -selector c-smoke` for the first DV/SW smoke wiring. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| Real CPU execution | Later DV/RTL issue | `c-smoke` is not an RTL execution test until simulator and CPU backends exist. |
