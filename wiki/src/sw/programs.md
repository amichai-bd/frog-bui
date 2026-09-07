# Workshop Software Programs

FROG software images are small freestanding programs with explicit selectors,
observable effects, signatures, and validation boundaries. The builder produces
all four CPU/display memory images from one manifest for each image selector.

## Programs

| Selector | Class | Contract |
| --- | --- | --- |
| `c-smoke` | Simulation-first platform self-check | Exercises reusable MMIO, UART, VGA, keyboard, callback-input, caller-owned cursor, formatting, parsing, bounded-line, scan APIs, and identical default FROG stdio behavior through PS/2/UART source adapters. `frog_smoke_signature` is `0x46524f47` on zero errors or `0xbad00000 | error_count`. |
| `mmio-basic` | Simulation-first demo | Writes LEDR `0x155`, HEX0-HEX5 patterns for digits 0-5, and VGA color `0xf4`, then checks the writable mirrors. `frog_demo_signature` is `0x4d4d494f` (`MMIO`) on success. |
| `vga-pixel-smoke` | Simulation-first demo | Clears the 80x30 text grid, writes `FROG VGA PIXEL SMOKE`, installs a 16-row custom glyph at codepoint `0x01`, places it on row 2, and selects color `0xf1`. `frog_demo_signature` is `0x56474150` (`VGAP`) on success. |
| `console-demo` | Simulation-first demo | Host validation feeds deterministic Set-2 bytes through source callbacks. The RISC-V build arbitrates PS2 and packet-UART Set-2 input into source-free events, recovers malformed input, renders `FROG CONSOLE` with color `0xe0`, clears errors, and disables PS2 receive. `frog_demo_signature` is `0x434f4e53` (`CONS`) on success. |
| `hello-name` | Minimal FROG stdio reference | Includes only `frog/stdio.h`, prints `What is your name? `, scans one bounded word, and prints `Hello <name>!`. The same application accepts physical PS/2 or packet-UART Set-2 input without a source branch. `frog_demo_signature` is `0x48454c4f` (`HELO`) on success. |
| `hello-name-explicit` | Self-contained teaching reference | Reimplements the exact polling stack locally, with no includes: PS/2/UART FIFO adapters, source arbitration, Set-2 decoding, VGA output, line editing, and the small `%s` formatter/scanner. It retains the normal CRT0 and linker script and has the same behavior/signature as `hello-name`. |
| `fpga-demo` | Board-visible UART/VGA demo image | Shows a framed FROG Math Pond with visible solved/streak counters and `PS2 / UART INPUT READY`. The shared keyboard-event API accepts physical PS/2 or packet-UART Set-2 input for a yes/no start menu, complete multi-digit answer lines, Backspace, Enter, and `q`. It cycles through six fixed questions; wrong answers retry and reset the streak, while correct answers advance and run an LEDR0-to-LEDR9 chase. It writes `0x46504741` (`FPGA`) to `frog_demo_signature`, records input count/last character, mirrors input/results on VGA, and maintains the waiting heartbeat. |
| `snake-game` | Board-visible VGA game | Opens on an inert Pond Patrol landing page and starts only after Enter. It runs a 44x21 bounded Snake pond with four direction-correct custom head glyphs, custom body and animated-apple glyphs, deterministic apples, LED score, pause/restart/quit, and collision/game-over state. The relaxed base pace and 2:1 vertical delay compensate for the VGA font cell's 8x16 shape, producing equal physical-pixel velocity horizontally and vertically. Enter/WASD/P/R/Q arrives as source-agnostic Set-2 events from physical PS/2 or packet UART. `frog_demo_signature` is `0x534e414b` (`SNAK`) after initialization. |
| `dino-game` | Board-visible VGA game | Opens on an inert Lily Leap landing page and starts only after Enter. It runs an endless FROG Runner with distinct custom crouching/jumping frog glyphs, reed obstacles, a jump arc, deterministic spacing, current/best score, LED progress, pause/restart/quit, and persistent crash state. Space is recognized directly as a source-agnostic keyboard event; Enter/W and P/R/Q use the same physical PS/2 or packet-UART event path. `frog_demo_signature` is `0x44494e4f` (`DINO`) after initialization. |
| `tic-tac-toe` | Board-visible VGA game | Opens on an inert Lily League landing page and starts only after Enter, then prompts for two player names and 1-9 rounds, alternates large three-row X/O artwork on a lily-league board, tracks wins/draws, and announces the match winner. Names and rounds use FROG `scanf`; move keys 1-9 arrive immediately as source-agnostic Set-2 events from physical PS/2 or packet UART. `frog_demo_signature` is `0x54494354` (`TICT`) after initialization. |
| `tetris-game` | Board-visible VGA game | Opens on an inert landing page and starts only after Enter. It runs a deterministic 10x18 text-mode Tetris board with all seven tetrominoes. One logical cell is one visible 16x16 square made from two seamless 8x16 hardware-glyph halves: empty cells use a dotted grid outline, active and locked cells use the same filled block, and the ghost uses a simple outline. The game also provides an exact graphical next-piece preview, opening practice pieces, line clearing, level-based gravity, and A/D/W/S/Space/P/R/Q controls. Holding S selects four-times-faster soft-drop gravity; Space lands and locks once on the decoded press event. Input actions never award points: each successfully locked piece contributes exactly its occupied-cell count, once, while `LINES` separately counts clears. Input arrives as source-agnostic Set-2 events from physical PS/2 or packet UART; the complete 80x30 screen remains readable through live UART host access while the CPU runs. `frog_demo_signature` is `0x54455452` (`TETR`) after initialization. |
| `frog-welcome` | Default standalone board demo image | Boots directly into the FROG-branded VGA status screen, uses `SW[2:0]` for eight display modes, advances a six-entry word table once per `KEY1` press, and updates VGA, LEDR, and all six active-low HEX/decimal-point outputs from one state snapshot. `frog_demo_signature` is `0x57454c43` (`WELC`) after initialization. |
| `rv32i-smoke` | Directed assembly smoke | Covers arithmetic, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |
| `rv32i-conformance-*` | Focused DV assembly programs | Eleven descriptor-owned programs cover the claimed base integer instruction matrix, hazards, wrong-path suppression, reserved encodings, FENCE/FENCE.I policy, and precise alignment traps. Run them through `-rv32i_conformance -level level0|level1|level2|all`; generated selector manifests stay below ignored `workdir/build/rv32i_conformance/`. |
| `illegal-trap-runtime` | Executable CSR/trap self-check | Executes CSRRW/CSRRS/CSRRC and all three immediate forms, zero-source/`rd=x0` cases, then three illegal encodings. Logs cause/PC/instruction, advances `mepc`, resumes through `mret`, writes signature `0x54524150`, and exposes LEDR `3` on success. |

Issue #181 originally requested a 10x20 board. The later, merged Issue #220
deliberately delivered 10x18 so the title, status row, bordered playfield,
side-panel controls, and footer guidance retain separation within the 80x30 VGA
text layout. The 10x18 geometry is the superseding product decision; verification
pins it rather than changing a working board back to 10x20 for stale issue
bookkeeping.

The three deterministic demos write `0xbad00000 | error_count` when a local
readback check fails. `fpga-demo` is intentionally non-returning; its signature
means the question/wait state initialized, not that an answer arrived or that
physical hardware was validated. Its application interaction consumes the CPU
MMIO input FIFO and never uses a host memory write or answer-ready flag.

For both hello-name selectors, hardware stores raw Set-2 bytes in its PS/2 or
UART application-input FIFO until software polls and pops them through MMIO.
Software owns prefix/state translation and VGA echo. Editable ASCII first lives
in the scanner's bounded stack line, then `%15s` copies the first word into
`main`'s caller-owned 16-byte `name_bytes` array. No heap or interrupt is used.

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

### Tetris Simulation And Board Play

Validate the image/test wiring, then execute the deterministic ModelSim/Questa
scenario. On a split Windows/WSL host, the second command builds with the WSL
RISC-V toolchain and runs the native simulator:

```text
python tools/build/frog_builder.py -software_image_sim -selector tetris-game -dry_run
python tools/build/frog_builder.py -software_image_sim -selector tetris-game -software_toolchain wsl
```

The executed test uses the production game source with only
`FROG_TETRIS_LOOP_DELAY=1` as a descriptor-owned simulation pacing define. It
observes the inert landing page, starts with a packet-UART Enter event, proves
A/D/W/S do not alter score, and places the five deterministic opening O pieces.
It requires a visible two-line clear with score `000020`, lines `002`, level
`02`, speed `350MS`, dotted logical-cell grid glyphs, filled active cells,
outlined ghost cells, and an exact next-piece preview. Hosted rendering checks
also require one four-cell piece to occupy exactly four visible block pairs both
before and after locking. Normal software-image and FPGA builds retain the
production delay.

To play on a DE10-Lite already running the compatible host-access SOF, build and
load the normal image, then start the acknowledged Set-2 keyboard frontend:

```text
python tools/build/frog_builder.py -software_image -selector tetris-game -software_toolchain wsl
python tools/uart_ctrl/uart_ctrl.py --port <port> --transport d2xx --baud 1000000 load-image --image-manifest workdir/build/software_images/tetris-game/tetris-game.image.json
python tools/uart_ctrl/uart_ctrl.py --port <port> --transport d2xx --baud 1000000 interactive-keyboard
```

Use Enter to start, A/D to move, W to rotate, S to soft drop, Space to hard
drop, P to pause, R to return to the landing page, and Q to stop. Ctrl+C exits only the host keyboard client; the
CPU game continues. A physical PS/2 keyboard uses the same controls immediately
after the image is loaded. No application switch or PS/2-versus-UART branch is
needed: both transports feed `frog_keyboard_input_poll`, which returns the same
`frog_keyboard_event_t` stream to Tetris.

### Interactive Answer Workflow

In the FPGA Control Center, select Math Challenge and press Play. After the
verified Ready state, focus Laptop Game Controls or use Application Input.

Type `yes` and press Enter to start. On the first question type `5` and observe
`WRONG, TRY AGAIN.`, then send `4` and observe `CORRECT! LED PARTY!` plus the
LEDR0-to-LEDR9 chase. The next question accepts the multi-digit answer `56` as
one line. Type `q` at any answer prompt to return to the start menu; `no` keeps
the game exited until `yes`. While waiting,
LEDR0 stays on and LEDR8 toggles as the CPU-running heartbeat. The done value
is replaced by the correct-answer LED chase before the waiting heartbeat
resumes. Application-input is a normal packet command and does not halt the CPU.
Each make and break event is independently acknowledged without retry. Enter
and Backspace use their canonical Set-2 taps. The finite `input-key` command
remains available for scripts, while the GUI keeps typed input visible as the
CPU program waits for Enter.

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

UART packet debug/load and live input remain available through the same endpoint.
`fpga-demo` and `console-demo` use `frog/keyboard_input.h` so their
application loops consume identical `frog_keyboard_event_t` values from
physical PS/2 or Set-2 packets. Snake, Runner, Tic-Tac-Toe, and Tetris use the
same source-aware keyboard API. The executable SoC
harness now covers `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, `console-demo`, and `tetris-game`.
`fpga-demo`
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
`uart-application-input`, and `tetris-game` through
CPU/memory/MMIO RTL. The `uart-application-input` selector additionally sends a
serialized packet through the real dispatcher/FIFO, observes the CPU's retired
UART MMIO read, proves retirement before/during/after input, and excludes
host-memory, halt, and reset-PC requests. The `c-smoke` test checks the committed stream and final
public VGA state after its target-side console-I/O self-check. The VGA test
adds timed digital scanout oracles; the console test combines serialized PS2
frames and packet-UART Set-2 bytes, checks source retention across `E0`, and
checks translation/recovery and rendered state. `-dry_run` validates
only the plan. None of these simulator results is physical display, keyboard,
FPGA, or board evidence.


## Snake Joystick Controls

See [wiring and physical quick test](../fpga/de10_lite/joystick.md) and
[shared API ownership](platform-stack/platform-libraries.md#directional-input-joystick-and-keyboard).

`snake-game` uses the shared `frog/directional_input.h` software helper on
an FPGA containing joystick support. For the verified 3.3 V DE10-Lite wiring,
centers are approximately X=1350/Y=1360; a 450-count neutral zone and dominant-axis
selection map tilt to WASD directions. Neutral leaves keyboard steering available;
without either direction request, the current heading is retained. A small input
layer chooses the last keyboard direction received in a tick, or the joystick
direction when no keyboard direction arrived. Keyboard wins simultaneous input
for that tick; a held tilt is considered again on the next tick. One Snake-owned
reversal check compares the chosen request with the last actual movement, so
queued turns cannot bypass the 180-degree rule. Steering is applied when moving,
not while paused. Keyboard release events do not stop draining queued presses.
P and a simultaneous joystick click produce one pause/resume toggle.
Click starts, toggles pause/resume, and restarts after a collision. A held button
produces one action; a fresh release/press is required after deployment with SW
held. Sampling during movement delays retains short qualified taps. Existing
PS/2 and packet keyboard controls remain available. The GUI launches the game;
continuous gameplay is on the board VGA monitor, without host joystick polling.
Other game selectors retain their existing keyboard controls.

Validation: the existing software-demo host harness exercises center jitter,
four directions, dominant diagonals, single-action held presses and queued taps.
It also feeds PS/2 and UART Set-2 streams through the actual keyboard decoder to
check centered keyboard input, release draining, simultaneous-source priority,
reversal rejection, Enter/R/Q, and combined pause requests. Both controls work in
the same `snake-game` image with no input-mode selection. Laptop keyboard input
requires focusing the GUI Games controller; physical PS/2 input does not.
Build with `-software_image -selector snake-game -software_toolchain wsl`, then
use GUI Games / FROG Snake / Play to deploy through the existing UART loader.


## Tic-Tac-Toe joystick board selection

The `tic-tac-toe` selector preserves its name entry (`%15s`, one word of at most
15 characters, Backspace editing), round count 1-9, digits 1-9 selection, and
Enter between rounds. Names retain case; the GUI accepts letters, digits and
Space/Backspace/Enter. Space separates words in `%s`; it is not a multiword-name
feature.

A bracket cursor starts at cell 5 each round. Joystick directions move one cell
left/right/up/down, clamp at edges, and require 100 ms of continuous CENTER
before another step. A single neutral sample, threshold chatter, or a brief
center crossing while the stick springs back cannot rearm movement. The same
neutral qualification applies at round start. Time comes from the existing
CPU cycle counter (2,500,000 cycles at 25 MHz); the selector declares Zicsr
for that read. Joystick ADC thresholds and the shared direction API are unchanged.
Directions come from `frog_joystick_direction()`; button edges come from the
shared directional-input helper. No raw ADC thresholds live in this game.
Click chooses the highlighted open cell for the current player. An occupied
cell leaves the turn unchanged. Digits take priority over a simultaneous click.
Holding the button cannot place the next player's mark. Each occupied cell
renders exactly one normal X/O at its center, with brackets around the selected
cell. Match scoring, names and board dimensions are unchanged.

Host tests cover real Set-2 name entry through stdio, Backspace, digit selection,
cursor boundaries/recentering, occupied cells, and exact X/O cell counts.
Cursor tests cover all 36 cell/direction combinations, held tilts, brief neutral
glitches, the exact 100 ms boundary, and cycle-counter wraparound.
