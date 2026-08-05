# Software Image Artifacts

## TLDR

This page is about Software Image Artifacts. This page define generated software-image artifact contracts.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define generated software-image artifact contracts.

## Contract

| Artifact | Contract |
| --- | --- |
| Checked-in selector schema | `frog.software_image.v1` records selector, architecture/ABI, sources, linker script, regions, sections, expected signature, artifact suffixes, and output root. |
| Generated image schema | `frog.generated_software_image.v1` records successful build status, resolved memory regions, IMEM/DMEM/VGA-text/VGA-font MIF paths, hashes, toolchain details, sections, diagnostics, and the complete generated artifact inventory. UART `load-image` consumes this generated manifest, not the checked-in selector. |
| Registered selectors | `c-smoke`, `mmio-basic`, `vga-pixel-smoke`, `console-demo`, and `fpga-demo` use the same artifact schema and isolated output roots. |
| Output root | Builder writes only below `workdir/build/software_images/<selector>/`. |
| Required outputs | ELF, map, size, symbols, disassembly, BIN, Intel HEX, IMEM BIN/MIF, DMEM BIN/MIF, VGA text BIN/MIF, VGA font BIN/MIF, and generated image manifest. |
| Debug fallback | `nm -n` normally writes symbols. If unavailable or host-blocked, `objdump -t` supplies the symbols sidecar with a diagnostic note; required images remain valid. |
| Reproducibility | Sources compile to stable named objects before linking. The manifest records input/output hashes, toolchain/flags, ISA/ABI, entry address, region/section layout, memory outputs, diagnostics, and success status. Generated artifacts are ignored output. |
| Failure policy | A rebuild removes prior declared outputs before validation/build; missing inputs, unresolved symbols, region overflow, or required conversion failure returns nonzero and cannot leave a stale success manifest. |

`-dry_run` is hosted-safe and validates the plan without a toolchain. A real
build requires a complete `riscv64-unknown-elf-*` or
`riscv32-unknown-elf-*` bare-metal GCC toolchain on `PATH`.

`memory_outputs` uses the stable keys `imem`, `dmem`, `vga_text`, and
`vga_font`. A consumer must use the corresponding base and size from
`memory_regions`; it must not infer addresses from filenames. VGA MIFs are
full-region depth with zero range fill, while explicit linked words carry the
initial text/font bytes.
