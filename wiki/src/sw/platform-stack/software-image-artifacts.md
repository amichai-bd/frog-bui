# Software Image Artifacts

## TLDR

This page is about Software Image Artifacts. This page define generated software-image artifact contracts.

Use this page when connecting target software to the hardware contract. The main thing to notice is how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.


Purpose: define generated software-image artifact contracts.

## Contract

| Artifact | Contract |
| --- | --- |
| Manifest schema | `frog.software_image.v1` records selector, architecture/ABI, sources, linker script, regions, sections, expected signature, artifact suffixes, and output root. |
| First selector | `c-smoke` is the first software-image selector. |
| Output root | Builder writes only below `workdir/build/software_images/<selector>/`. |
| Required outputs | ELF, map, size, symbols, disassembly, BIN, Intel HEX, IMEM BIN/MIF, DMEM BIN/MIF, and generated image manifest. |
| Debug fallback | `nm -n` normally writes symbols. If unavailable or host-blocked, `objdump -t` supplies the symbols sidecar with a diagnostic note; required images remain valid. |
| Reproducibility | The generated manifest records paths, byte sizes, and SHA-256 digests. Generated artifacts are ignored output, never committed source. |

`-dry_run` is hosted-safe and validates the plan without a toolchain. A real
build requires a complete `riscv64-unknown-elf-*` or
`riscv32-unknown-elf-*` bare-metal GCC toolchain on `PATH`.
