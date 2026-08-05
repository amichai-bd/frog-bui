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

`c-smoke` compiles the MMIO, bounded VGA text/font, Set-2 keyboard, and
callback-driven console helpers. Its target-side self-check exercises
representative API success/failure paths and writes
`frog_smoke_signature = 0x46524f47` only when every check passes; failures write
`0xbad00000 | error_count`. The generated manifest supplies consumable IMEM,
DMEM, VGA text, and VGA font MIF files. Builder dry-run and source-contract
tests validate the plan but do not claim target execution; executing the C
image through the CPU/SoC remains Issue #28.
