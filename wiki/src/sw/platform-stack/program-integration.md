# Program Integration

## TLDR

This page is about Program Integration. This page define how named software programs connect to builder and DV flows.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define how named software programs connect to builder and DV flows.

## Seed Contract

| Area | Contract |
| --- | --- |
| Selector naming | Software-image tests use stable selectors; the first selector is `c-smoke`. |
| Builder entrypoint | `python tools/build/frog_builder.py -software_image -selector c-smoke` builds the declared image artifacts. Add `-dry_run` for hosted-safe plan validation. |
| DV entrypoint | `python tools/build/frog_builder.py -software_image_sim -selector c-smoke` validates the first DV/SW smoke wiring. |
| CPU execution entrypoint | `python tools/build/frog_builder.py -fibonacci_cpu_smoke` builds `fibonacci-cpu-smoke`, loads its generated IMEM/DMEM content into the real CPU simulation, and checks CPU-written fifth/sixth values `3`/`5` plus completion signature `0x4649424f`. |

`c-smoke` writes `frog_smoke_signature = 0x46524f47` in DMEM. The generated
manifest supplies consumable IMEM, DMEM, VGA text, and VGA font MIF files;
executing that C image in CPU simulation remains the dependent DV integration
step owned by Issue #28.

The Fibonacci selector is the focused Issue #114 exception to that deferral.
Its `.frog_fibonacci` result block is retained at the start of DMEM and checked
directly by DV. A build-only result, host recomputation, UART output, or VGA
output cannot satisfy this execution test.
