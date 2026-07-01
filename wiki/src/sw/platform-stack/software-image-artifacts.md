# Software Image Artifacts

Purpose: define generated software-image artifact contracts.

## Seed Contract

| Artifact | Contract |
| --- | --- |
| Manifest schema | `frog.software_image.v0` records selector, source files, linker script, memory map, reserved sections, and expected signature. |
| First selector | `c-smoke` is the first software-image selector. |
| Generated manifest | Builder writes `workdir/build/software_images/c-smoke/c-smoke.image.json`. |
| Binary outputs | ELF, HEX, BIN, and MIF outputs are future generated artifacts, not source. |

Hosted validation checks wiring without requiring a RISC-V compiler backend.
