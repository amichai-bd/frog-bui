# Linker Script

## TLDR

This page is about Linker Script. This page define linker memory layout and image-facing sections.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define linker memory layout and image-facing sections.

## Seed Contract

| Area | Contract |
| --- | --- |
| Address map | Bases and sizes come from `cfg/memory_map.yaml` via `src/sw/include/frog/memory_map.h`; do not hard-code a second map in the linker script comments alone. |
| IMEM placement | `.text` and `.rodata` map to IMEM at `FROG_IMEM_BASE`. |
| DMEM placement | `.data`, `.bss`, and the smoke signature map to DMEM at `FROG_DMEM_BASE`. |
| Stack | `__stack_top` is provided by the linker script at the top of DMEM. |
| Reserved sections | `.vga_text` and `.vga_font` are reserved for later image artifacts at the VGA windows named by the memory map. |

ELF/HEX/MIF generation is declared by the software-image flow, but compiler and
binary backend details mature in later SW/tool issues.
