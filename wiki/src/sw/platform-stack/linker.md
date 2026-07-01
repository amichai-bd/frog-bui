# Linker Script

Purpose: scaffold linker script memory layout, sections, symbols, and image-facing behavior.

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
| IMEM placement | Seeded | `.text` and `.rodata` map to IMEM at `0x00000000`. |
| DMEM placement | Seeded | `.data`, `.bss`, and the smoke signature map to DMEM at `0x10000000`. |
| Reserved image sections | Seeded | `.vga_text` and `.vga_font` are reserved for later image artifacts. |

## Open Questions

| Question | Owner | Resolution |
| --- | --- | --- |
| Generated formats | Later SW issue | ELF/HEX/MIF generation is declared but not implemented yet. |
