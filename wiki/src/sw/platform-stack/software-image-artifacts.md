# Software Image Artifacts

This page defines generated software-image artifact contracts.

Use this page when connecting target software to the hardware contract. Focus on how startup, linker placement, runtime helpers, device APIs, display support, console/input, and image artifacts remain deterministic and reproducible.



## Contract

| Artifact | Contract |
| --- | --- |
| Checked-in selector schema | `frog.software_image.v1` records selector, architecture/ABI, sources, linker script, regions, sections, expected signature, artifact suffixes, and output root. A user-facing game may additionally carry `gui.category: game` metadata for its title, exact controls, accepted Set-2 keys, and on-screen buttons; this metadata never changes build or artifact authentication rules. |
| Generated image schema | `frog.generated_software_image.v1` records successful build status, canonical memory-map schema/hash and exact region metadata, translation-unit hashes, conservative dependency hashes for the selector manifest/public headers/linker/map, IMEM/DMEM/VGA-text/VGA-font paths and hashes, toolchain details, sections, diagnostics, and the complete generated artifact inventory. UART `load-image` consumes this generated manifest, not the checked-in selector. |
| Registered selectors | `c-smoke`, `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, `console-demo`, `fpga-demo`, `frog-welcome`, `snake-game`, `dino-game`, `tic-tac-toe`, `tetris-game`, `hello-name`, and `hello-name-explicit` use the same artifact schema and isolated output roots. |
| Output root | Builder writes only below `workdir/build/software_images/<selector>/`. |
| Required outputs | ELF, map, size, symbols, disassembly, BIN, Intel HEX, IMEM BIN/MIF, DMEM BIN/MIF, VGA text BIN/MIF, VGA font BIN/MIF, and generated image manifest. |
| Debug fallback | `nm -n` normally writes symbols. If unavailable or host-blocked, `objdump -t` supplies the symbols sidecar with a diagnostic note; required images remain valid. |
| Reproducibility | Sources compile to stable named objects before linking. The manifest records source/dependency/output hashes, toolchain/flags, ISA/ABI, entry address, region/section layout, memory outputs, diagnostics, and success status. Generated artifacts are ignored output. |
| Failure policy | A rebuild removes prior declared outputs before validation/build; missing inputs, unresolved symbols, region overflow, required conversion failure, or failure of both `nm` and `objdump -t` returns nonzero and cannot leave a stale success manifest. |

`-dry_run` is hosted-safe and validates the plan without a toolchain. The
default real build requires a complete `riscv64-unknown-elf-*` or
`riscv32-unknown-elf-*` bare-metal GCC toolchain on the native host `PATH`.
On Windows, `-software_toolchain wsl` explicitly selects the default WSL
distribution instead. That distribution must contain the complete GCC,
`objcopy`, `objdump`, and `size` set; `nm` retains the documented fallback, and
`setsid`, GNU `timeout`, and external `kill` are required for verified
process-group containment. The builder translates only repository-local paths
through `wslpath`, runs the
tools in WSL, kills and verifies the command group after every direct-tool exit,
and leaves generated artifacts in the normal Windows `workdir/` tree.

The generated manifest records `toolchain.backend` as `native` or `wsl`.
Consumers apply the same selector, path-containment, and SHA-256 checks in both
cases; selecting WSL does not permit a prebuilt fallback or relax any required
artifact check.

`memory_outputs` uses the stable keys `imem`, `dmem`, `vga_text`, and
`vga_font`. A consumer must use the corresponding base and size from
`memory_regions`; it must not infer addresses from filenames. VGA MIFs are
full-region depth with zero range fill, while explicit linked words carry the
initial text/font bytes.


## Canonical Memory-Map Provenance

A successful manifest must carry `memory_map`, `memory_map_schema`,
`memory_map_sha256`, and exact per-image-region `base`, `size`, `access`, and
`image` metadata. Software-image build/dry-run, UART load-image, and FPGA
materialization and MIF reload reject missing, stale, or substituted metadata.
Reload consumes this same manifest through the validated board/canonical model,
replaces all four declared region outputs (ten bound RAM MIFs after VGA lane
derivation), and never infers addresses from filenames or introduces another map.

## Executable SoC Consumer

`-software_image_sim` consumes the four binary artifacts and the generated
manifest as one unit. A normal run first rebuilds and then applies the same
generated-manifest validator used by `-prebuilt`; a compiler success response
alone is insufficient. The validator checks selector/status/schema, repository
path containment, translation units, selector manifest, every public software
header, linker script, current canonical memory-map schema/hash, and every
artifact SHA-256 before simulation. The simulation records a SHA-256 of that
generated manifest and passes manifest-derived region length/first/last
sentinels to the reusable loader. Dry-run writes nothing and reports only
`planned`; an artifact build or manifest check alone is not CPU/SoC execution
evidence.
