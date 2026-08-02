# Linker Script

## TLDR

This page is about Linker Script. This page define linker memory layout and image-facing sections.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define linker memory layout and image-facing sections.

## Contract

| Area | Contract |
| --- | --- |
| Address map | `src/sw/frog.ld` mirrors the checked-in regions in `cfg/memory_map.yaml`; reviewers must update both when a region moves. |
| IMEM placement | `.text` and `.rodata` map to IMEM at `FROG_IMEM_BASE`. |
| DMEM placement | `.data`, `.bss`, and the smoke signature map to DMEM at `FROG_DMEM_BASE`. |
| Stack | `__stack_top` is the top of DMEM; `__stack_bottom` reserves the upper 4 KiB and the link fails if data/BSS overlaps it. |
| Reserved sections | `.vga_text` and `.vga_font` are reserved for later image artifacts at the VGA windows named by the memory map. |

The linker exports `__data_start`, `__data_end`, `__bss_start`, `__bss_end`,
`__stack_size`, `__stack_bottom`, and `__stack_top`. Linker MEMORY bounds reject
IMEM/DMEM section overflow; an assertion protects the reserved stack. The
builder extracts `.text` into IMEM and `.data` into DMEM.
