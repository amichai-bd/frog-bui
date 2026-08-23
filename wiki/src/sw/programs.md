# Workshop Software Programs

FROG software images are small freestanding programs with explicit selectors,
observable effects, signatures, and validation boundaries. The builder produces
all four CPU/display memory images from one manifest for each image selector.

## Programs

| Selector | Class | Contract |
| --- | --- | --- |
| `c-smoke` | Simulation-first platform self-check | Exercises the reusable MMIO, VGA, keyboard, and callback-console APIs. `frog_smoke_signature` is `0x46524f47` on zero errors or `0xbad00000 | error_count`. |
| `mmio-basic` | Simulation-first demo | Writes LEDR `0x155`, HEX0-HEX5 patterns for digits 0-5, and VGA color `0xf4`, then checks the writable mirrors. `frog_demo_signature` is `0x4d4d494f` (`MMIO`) on success. |
| `vga-pixel-smoke` | Simulation-first demo | Clears the 80x30 text grid, writes `FROG VGA PIXEL SMOKE`, installs a 16-row custom glyph at codepoint `0x01`, places it on row 2, and selects color `0xf1`. `frog_demo_signature` is `0x56474150` (`VGAP`) on success. |
| `console-demo` | Simulation-first demo | Host validation feeds deterministic Set-2 bytes through the callback API. The RISC-V build enables and polls PS2 MMIO through the same state-aware console translator, rejects a malformed entry, renders `FROG CONSOLE` with color `0xe0`, clears errors, and disables receive. `frog_demo_signature` is `0x434f4e53` (`CONS`) on success. |
| `fpga-demo` | Board-visible UART/VGA demo image | Shows `WHAT IS 2 + 2?` on a black-on-white VGA screen, writes `0x46504741` (`FPGA`) to `frog_demo_signature`, sets LEDR to waiting value `1`, and polls the LEDR mirror. The UART/debug operator halts the CPU, writes up to four answer bytes at row 10/column 40 (`0x20001348`), writes LEDR answer-ready value `2`, and resumes. The CPU then displays `ANSWER RECEIVED - THANK YOU` and sets LEDR to done value `0x155`. |
| `frog-welcome` | Default standalone board demo image | Boots directly into the FROG-branded VGA status screen, uses `SW[2:0]` for eight display modes, advances a six-entry word table once per `KEY1` press, and updates VGA, LEDR, and all six active-low HEX/decimal-point outputs from one state snapshot. `frog_demo_signature` is `0x57454c43` (`WELC`) after initialization. |
| `rv32i-smoke` | Directed assembly smoke | Covers arithmetic, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |
| `rv32i-conformance-*` | Focused DV assembly programs | Eleven descriptor-owned programs cover the claimed base integer instruction matrix, hazards, wrong-path suppression, reserved encodings, FENCE/FENCE.I policy, and precise alignment traps. Run them through `-rv32i_conformance -level level0|level1|level2|all`; generated selector manifests stay below ignored `workdir/build/rv32i_conformance/`. |
| `illegal-trap-runtime` | Executable CSR/trap self-check | Executes CSRRW/CSRRS/CSRRC and all three immediate forms, zero-source/`rd=x0` cases, then three illegal encodings. Logs cause/PC/instruction, advances `mepc`, resumes through `mret`, writes signature `0x54524150`, and exposes LEDR `3` on success. |

The three deterministic demos write `0xbad00000 | error_count` when a local
readback check fails. `fpga-demo` is intentionally non-returning; its signature
means the question/wait state initialized, not that an answer arrived or that
physical hardware was validated. UART debug memory access requires the CPU to
be halted, so the host must use the documented halt/one-word-burst-write/resume
sequence.

`frog-welcome` is also intentionally non-returning and needs no host action.
Its VGA screen uses white text on a black background. Its modes are word label,
word hex, low 16 bits, index, switches, walking LED, inverted word, and word XOR
switches. The six-entry sequence is `SHARON`, `HILA`, `AMICHA`, `F00D`, `BEEF`,
and `CAFE`. The SHARON entry drives `SHArOn` on HEX5 through HEX0 and reports
that exact representation in the VGA HEX field. Other seven-segment letters use
the same readable approximations where the hardware cannot form them exactly,
including M/N as n, I as 1, and R as r. The DE10-Lite keys are board-debounced,
so software uses a `KEY1` rising edge and requires release before another
advance.

### UART Answer Workflow

After `fpga-demo` is running, the question is visible, and LEDR shows `1`, write
the answer `4` as the little-endian word `0x20202034`, signal answer-ready, and
resume. One-word `burst-write` is used because the physical single-word `write`
opcode is part of the transport-reliability investigation in Issue #164:

```text
python tools/uart_ctrl/uart_ctrl.py --port <port> halt
python tools/uart_ctrl/uart_ctrl.py --port <port> burst-write 0x20001348 0x20202034
python tools/uart_ctrl/uart_ctrl.py --port <port> burst-write 0x20000038 0x00000002
python tools/uart_ctrl/uart_ctrl.py --port <port> resume
```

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
retains its independent question/answer behavior, while `frog-welcome` is the
default base-SOF selector and runs locally after reset.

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

The conformance programs use the same verified image pipeline with
`rv32i_zicsr_zifencei`/`ilp32`, the public linker/runtime contract, a shared trap
handler, per-program signatures, and exact trap counts. Hosted CI validates all
eleven descriptors and generated-image plans without writing artifacts. Real
Windows simulation uses `-software_toolchain wsl` to cross-compile, then runs
ModelSim/Questa natively; only that real run is execution evidence.

`-software_image_sim` builds and executes `mmio-basic`, `illegal-trap-runtime`,
`vga-pixel-smoke`, and `console-demo` through CPU/memory/MMIO RTL. The VGA test
adds timed digital scanout oracles; the console test injects serialized PS2
frames and checks translation/recovery and rendered state. `-dry_run` validates
only the plan. None of these simulator results is physical display, keyboard,
FPGA, or board evidence.
