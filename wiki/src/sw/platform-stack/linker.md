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
| DMEM placement | `.data`, `.bss`, and smoke signatures map to DMEM at `FROG_DMEM_BASE`. The retained `.frog_fibonacci` result block occupies the first DMEM words so DV can check CPU-produced values without a peripheral. |
| Stack | `__stack_top` is the top of DMEM; `__stack_bottom` reserves the upper 4 KiB and the link fails if data/BSS overlaps it. |
| VGA text placement | Loadable `.vga_text` maps to the 4096-byte VGA text window and retains the deterministic text seed. |
| VGA font placement | Loadable `.vga_font` maps to the 4096-byte VGA font window and retains the complete 4096-byte font asset. |

The linker exports `__data_start`, `__data_end`, `__bss_start`, `__bss_end`,
`__stack_size`, `__stack_bottom`, and `__stack_top`. Linker MEMORY bounds reject
IMEM/DMEM section overflow; an assertion protects the reserved stack. The
builder extracts `.text`, `.data`, `.vga_text`, and `.vga_font` into their
four named memory images. The VGA sections are not copied through DMEM startup;
their independent MIF/UART load paths place them directly in display memory.
