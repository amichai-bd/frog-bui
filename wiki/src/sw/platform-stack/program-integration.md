# Program Integration

Purpose: define how named software programs connect to builder and DV flows.

## Seed Contract

| Area | Contract |
| --- | --- |
| Selector naming | Software-image tests use stable selectors; the first selector is `c-smoke`. |
| Builder entrypoint | `python tools/build/frog_builder.py -software_image -selector c-smoke` validates software-image wiring. |
| DV entrypoint | `python tools/build/frog_builder.py -software_image_sim -selector c-smoke` validates the first DV/SW smoke wiring. |

`c-smoke` is a wiring and artifact-contract test until simulator and CPU
execution backends exist.
