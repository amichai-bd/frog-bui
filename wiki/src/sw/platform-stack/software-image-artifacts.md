# Software Image Artifacts

## TLDR

This page is about Software Image Artifacts. This page define generated software-image artifact contracts.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define generated software-image artifact contracts.

## Seed Contract

| Artifact | Contract |
| --- | --- |
| Manifest schema | `frog.software_image.v0` records selector, source files, linker script, memory map, reserved sections, and expected signature. |
| First selector | `c-smoke` is the first software-image selector. |
| Generated manifest | Builder writes `workdir/build/software_images/c-smoke/c-smoke.image.json`. |
| Binary outputs | ELF, HEX, BIN, and MIF outputs are future generated artifacts, not source. |

Hosted validation checks wiring without requiring a RISC-V compiler backend.
