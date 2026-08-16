# Workshop Software Programs

FROG software images are small freestanding programs with explicit selectors,
observable effects, signatures, and validation boundaries. The builder produces
all four CPU/display memory images from one manifest for each selector.

## Programs

| Selector | Class | Contract |
| --- | --- | --- |
| `c-smoke` | Simulation-first platform self-check | Exercises the reusable MMIO, VGA, keyboard, and callback-console APIs. `frog_smoke_signature` is `0x46524f47` on zero errors or `0xbad00000 | error_count`. |
| `mmio-basic` | Simulation-first demo | Writes LEDR `0x155`, HEX0-HEX5 patterns for digits 0-5, and VGA color `0xf4`, then checks the writable mirrors. `frog_demo_signature` is `0x4d4d494f` (`MMIO`) on success. |
| `vga-pixel-smoke` | Simulation-first demo | Clears the 80x30 text grid, writes `FROG VGA PIXEL SMOKE`, installs a 16-row custom glyph at codepoint `0x01`, places it on row 2, and selects color `0xf1`. `frog_demo_signature` is `0x56474150` (`VGAP`) on success. |
| `console-demo` | Simulation-first demo | Host validation feeds deterministic Set-2 bytes through the callback API. The RISC-V build enables and polls PS2 MMIO through the same state-aware console translator, rejects a malformed entry, renders `FROG CONSOLE` with color `0xe0`, clears errors, and disables receive. `frog_demo_signature` is `0x434f4e53` (`CONS`) on success. |
| `fpga-demo` | Board-visible demo image | Initializes the white-on-black VGA banner `HILA AND KEREN PRESENT: FROG `, writes `0x46504741` (`FPGA`) to `frog_demo_signature`, then continuously mirrors switches to LEDs, displays switch/key nibbles on HEX, and updates the VGA `SW`/`KEY` fields. Physical execution waits for the later board project and image reload/programming flows. |
| `rv32i-smoke` | Directed assembly smoke | Covers arithmetic, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |
| `illegal-trap-runtime` | Executable CSR/trap self-check | Executes CSRRW/CSRRS/CSRRC and all three immediate forms, zero-source/`rd=x0` cases, then three illegal encodings. Logs cause/PC/instruction, advances `mepc`, resumes through `mret`, writes signature `0x54524150`, and exposes LEDR `3` on success. |

The three deterministic demos write `0xbad00000 | error_count` when a local
readback check fails. `fpga-demo` is intentionally a non-returning live loop;
its signature means initialization completed, not that physical hardware was
validated.

## Build And Artifact Contract

Build any named C selector with:

```text
python tools/build/frog_builder.py -software_image -selector <selector>
```

Each checked-in manifest lists every source and produces ELF/debug sidecars,
BIN/HEX, IMEM/DMEM MIFs, VGA text/font MIFs, and one generated image manifest
below `workdir/build/software_images/<selector>/`. Consumers must load IMEM,
DMEM, VGA text, and VGA font from that same generated manifest.

The FPGA reload consumer uses the same selector and generated manifest. A real
`-mif_reload -selector <selector>` accepts only the matching successful current
full compile, verifies the manifest/map/artifact hashes, replaces IMEM, DMEM,
VGA text, and VGA font together, and assembles a fresh SOF. It does not alter a
program's behavior or claim physical-board execution.

UART remains the host debug/load transport; these programs do not implement a
CPU UART terminal or change UART register semantics. `console-demo` keeps its
callback source for host unit coverage and selects the nonblocking PS2 adapter
for the target build. The executable SoC harness now covers `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo`. `fpga-demo`
retains its independent build/board-facing behavior.

## Validation Boundary

Hosted tests compile and execute `mmio-basic`, `vga-pixel-smoke`, and
`console-demo` against guarded host memory, and hosted CI really cross-compiles
the four executable SoC selectors with the bare-metal RISC-V toolchain. The
`illegal-trap-runtime` manifest uses `rv32i_zicsr`/`ilp32` and links the
public trap entry/runtime. Its level1 SoC simulation loads every declared
region, compares all commits with the independent model, requires exactly
three trap retire events, and observes the signature plus LEDR. On split WSL /
Windows hosts, a compiler-absent Windows run may consume only a WSL-built image
whose selector, sources, public headers, linker script, canonical memory map,
generated manifest, and artifact hashes verify.

`-software_image_sim` builds and executes `mmio-basic`, `illegal-trap-runtime`,
`vga-pixel-smoke`, and `console-demo` through CPU/memory/MMIO RTL. The VGA test
adds timed digital scanout oracles; the console test injects serialized PS2
frames and checks translation/recovery and rendered state. `-dry_run` validates
only the plan. None of these simulator results is physical display, keyboard,
FPGA, or board evidence.
