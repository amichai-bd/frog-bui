# Workshop Software Programs

FROG software images are small freestanding programs with explicit selectors,
observable effects, signatures, and validation boundaries. The builder produces
all four CPU/display memory images from one manifest for each image selector.

## Programs

| Selector | Class | Contract |
| --- | --- | --- |
| `c-smoke` | Simulation-first platform self-check | Exercises reusable MMIO, UART, VGA, keyboard, callback-input, caller-owned cursor, formatting, parsing, bounded-line, and scan APIs. `frog_smoke_signature` is `0x46524f47` on zero errors or `0xbad00000 | error_count`. |
| `mmio-basic` | Simulation-first demo | Writes LEDR `0x155`, HEX0-HEX5 patterns for digits 0-5, and VGA color `0xf4`, then checks the writable mirrors. `frog_demo_signature` is `0x4d4d494f` (`MMIO`) on success. |
| `vga-pixel-smoke` | Simulation-first demo | Clears the 80x30 text grid, writes `FROG VGA PIXEL SMOKE`, installs a 16-row custom glyph at codepoint `0x01`, places it on row 2, and selects color `0xf1`. `frog_demo_signature` is `0x56474150` (`VGAP`) on success. |
| `console-demo` | Simulation-first demo | Host validation feeds deterministic Set-2 bytes through the callback API. The RISC-V build enables and polls PS2 MMIO through the same state-aware console translator, rejects a malformed entry, renders `FROG CONSOLE` with color `0xe0`, clears errors, and disables receive. `frog_demo_signature` is `0x434f4e53` (`CONS`) on success. |
| `fpga-demo` | Board-visible UART/VGA demo image | Shows a FROG Math Game welcome screen and `PACKET UART READY`. Packetized application input offers a yes/no start menu, reads complete multi-digit answer lines, accepts `q` to return to the menu, and cycles through six fixed questions of increasing difficulty. Wrong answers retry the same question; correct answers advance and run an LEDR0-to-LEDR9 chase. It writes `0x46504741` (`FPGA`) to `frog_demo_signature`, records input count/last byte, mirrors input/results on VGA, and maintains the waiting heartbeat. |
| `frog-welcome` | Default standalone board demo image | Boots directly into the FROG-branded VGA status screen, uses `SW[2:0]` for eight display modes, advances a six-entry word table once per `KEY1` press, and updates VGA, LEDR, and all six active-low HEX/decimal-point outputs from one state snapshot. `frog_demo_signature` is `0x57454c43` (`WELC`) after initialization. |
| `snake-game` | Board-visible unified-input game | Draws Snake on VGA and accepts W/A/S/D, P, R, and Q from either packetized `APPLICATION_INPUT` ASCII bytes or the existing physical PS/2 console adapter. Movement starts at a deliberately relaxed pace, accelerates once after every apple, remains bounded by a minimum tick delay, and displays the current score and speed level. `frog_demo_signature` is `0x534e414b` (`SNAK`) after initialization. |
| `rv32i-smoke` | Directed assembly smoke | Covers arithmetic, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |
| `rv32i-conformance-*` | Focused DV assembly programs | Eleven descriptor-owned programs cover the claimed base integer instruction matrix, hazards, wrong-path suppression, reserved encodings, FENCE/FENCE.I policy, and precise alignment traps. Run them through `-rv32i_conformance -level level0|level1|level2|all`; generated selector manifests stay below ignored `workdir/build/rv32i_conformance/`. |
| `illegal-trap-runtime` | Executable CSR/trap self-check | Executes CSRRW/CSRRS/CSRRC and all three immediate forms, zero-source/`rd=x0` cases, then three illegal encodings. Logs cause/PC/instruction, advances `mepc`, resumes through `mret`, writes signature `0x54524150`, and exposes LEDR `3` on success. |

The three deterministic demos write `0xbad00000 | error_count` when a local
readback check fails. `fpga-demo` is intentionally non-returning; its signature
means the question/wait state initialized, not that an answer arrived or that
physical hardware was validated. Its application interaction consumes the CPU
MMIO input FIFO and never uses a debug memory write or answer-ready flag.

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

Load and resume `fpga-demo`, then start the interactive packet frontend:

```text
python tools/uart_ctrl/uart_ctrl.py --port <port> interactive-input
```

Type `yes` and press Enter to start. On the first question type `5` and observe
`WRONG, TRY AGAIN.`, then send `4` and observe `CORRECT! LED PARTY!` plus the
LEDR0-to-LEDR9 chase. The next question accepts the multi-digit answer `56` as
one line. Type `q` at any answer prompt to return to the start menu; `no` keeps
the game exited until `yes`. While waiting,
LEDR0 stays on and LEDR8 toggles as the CPU-running heartbeat. The done value
is replaced by the correct-answer LED chase before the waiting heartbeat
resumes. Application-input is a normal packet command and does not halt the CPU.
Each key is sent as one acknowledged packet; Enter maps to `0x0d`, Backspace
maps to `0x08`, and Ctrl+C exits the host frontend. The finite
`application-input 0x79 0x65 0x73 0x0d` form remains available for scripts,
but a batched line plus carriage return can be rendered and cleared between VGA
scans. Per-key interactive input leaves the typed text visible while software
waits for Enter.

## Build And Artifact Contract

Build any named C selector with:

```text
python tools/build/frog_builder.py -software_image -selector <selector>
```

Each checked-in manifest lists every source and produces ELF/debug sidecars,
BIN/HEX, IMEM/DMEM MIFs, VGA text/font MIFs, and one generated image manifest
below `workdir/build/software_images/<selector>/`. Consumers must load IMEM,
DMEM, VGA text, and VGA font from that same generated manifest.

The FPGA reload consumer uses the target selector and generated manifest. A real
`-mif_reload -selector <selector>` defaults to the matching successful current
full compile; `-base_selector <base>` may name a different registered fit only
when its complete structural/project/database evidence remains current. Reload
verifies the manifest/map/artifact hashes, replaces IMEM, DMEM, VGA text, and
VGA font together, and assembles a fresh SOF. It does not alter a program's
behavior or claim physical-board execution.

For unified-UART board validation, build/reload Snake on the current math-game fit:

```text
python tools/build/frog_builder.py -mif_reload -selector snake-game -base_selector fpga-demo -software_toolchain wsl
python tools/build/frog_builder.py -safe_program -selector snake-game -base_selector fpga-demo -artifact_flow reload
python tools/uart_ctrl/uart_ctrl.py --port <port> interactive-input
```

The interactive frontend sends one acknowledged `APPLICATION_INPUT` packet per
key; it is not a raw UART endpoint and does not halt the CPU.

UART packet debug/load and live input remain available through the same endpoint;
`fpga-demo` uses the CPU input FIFO and public `frog/uart.h` API. `console-demo` keeps its
callback source for host unit coverage and selects the nonblocking PS2 adapter
for the target build. The executable SoC harness now covers `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo`. `fpga-demo`
retains its independent question/answer behavior, while `frog-welcome` is the
default base-SOF selector and runs locally after reset.

## Validation Boundary

Hosted tests compile and execute `mmio-basic`, `vga-pixel-smoke`, and
`console-demo` against guarded host memory, and hosted CI really cross-compiles
the five executable SoC selectors with the bare-metal RISC-V toolchain. The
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

`-software_image_sim` builds and executes `c-smoke`, `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, `console-demo`, and
`uart-application-input` through
CPU/memory/MMIO RTL. The `uart-application-input` selector additionally sends a
serialized packet through the real dispatcher/FIFO, observes the CPU's retired
UART MMIO read, proves retirement before/during/after input, and excludes
debug-memory, halt, and reset-PC requests. The `c-smoke` test checks the committed stream and final
public VGA state after its target-side console-I/O self-check. The VGA test
adds timed digital scanout oracles; the console test injects serialized PS2
frames and checks translation/recovery and rendered state. `-dry_run` validates
only the plan. None of these simulator results is physical display, keyboard,
FPGA, or board evidence.
