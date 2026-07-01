# Software Image Artifacts

Purpose: scaffold ELF, BIN, HEX, MIF, manifest, and debug artifact contracts for FROG software images.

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
| Manifest schema | Seeded | `frog.software_image.v0` describes selector, source files, linker script, memory map, reserved sections, and expected signature. |
| First selector | Seeded | `c-smoke` is the first software-image selector. |
| Generated manifest | Seeded | The builder writes `workdir/build/software_images/c-smoke/c-smoke.image.json`. |
| Binary artifacts | Deferred | ELF, HEX, BIN, and MIF outputs are future generated artifacts, not source. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| RISC-V compiler backend | Later SW/tool issue | Current hosted validation checks wiring without invoking `riscv*-elf-gcc`. |
