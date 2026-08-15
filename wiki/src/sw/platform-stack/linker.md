# Linker Script

This page defines linker memory layout and image-facing sections.

Use this page when connecting target software to the hardware contract. Focus on how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.



## Contract

| Area | Contract |
| --- | --- |
| Address map | The checked-in `MEMORY` block in `src/sw/frog.ld` is generated from `cfg/memory_map.yaml`; reviewers change the YAML and regenerate. |
| IMEM placement | `.text`, `.rodata`, and compiler-emitted `.srodata` map to IMEM at `FROG_IMEM_BASE`. |
| DMEM placement | `.data`, `.bss`, and the smoke signature map to DMEM at `FROG_DMEM_BASE`. |
| Stack | `__stack_top` is the top of DMEM; `__stack_bottom` reserves the upper 4 KiB and the link fails if data/BSS overlaps it. |
| VGA text placement | Loadable `.vga_text` maps to the 4096-byte VGA text window and retains the deterministic text seed. |
| VGA font placement | Loadable `.vga_font` maps to the 4096-byte VGA font window and retains the complete 4096-byte font asset. |

The linker exports `__data_start`, `__data_end`, `__bss_start`, `__bss_end`,
`__stack_size`, `__stack_bottom`, and `__stack_top`. Linker MEMORY bounds reject
IMEM/DMEM section overflow; an assertion protects the reserved stack. The
builder extracts `.text`, `.data`, `.vga_text`, and `.vga_font` into their
four named memory images. The VGA sections are not copied through DMEM startup;
their independent MIF/UART load paths place them directly in display memory.


## Generated Memory Regions

The `MEMORY` block in `src/sw/frog.ld` is a checked-in generated consumer of
`cfg/memory_map.yaml`. Region names, origins, lengths, attributes, and section
identities come from the canonical model. `OUTPUT_ARCH`, `ENTRY`, stack size,
and all `SECTIONS` placement/copy/zeroing behavior remain hand-owned here.
Regenerate with `-memory_map_generate`; `-memory_map_check` rejects drift.
