# Program Integration

Named freestanding programs connect to the builder through checked-in software
manifests and, where simulation-first behavior is declared, matching DV
descriptors. Generated CPU and display memories always come from one build.

## Selector Contract

| Selector | Builder integration | DV/board classification |
| --- | --- | --- |
| `illegal-trap-runtime` | CSR/illegal-trap runtime program and four memory outputs. | Executable level1 SoC test observes three traps, architectural recovery, signature, and LEDR. |
| `c-smoke` | Platform-library sources plus target-side self-checks. | Executable level1 SoC coverage checks signature, retire behavior, and final bounded-console VGA effects. |
| `mmio-basic` | Board MMIO write/readback program and four memory outputs. | Executable level1 SoC test observes the signature and MMIO effects. |
| `vga-pixel-smoke` | VGA text/font runtime plus custom-glyph program and four memory outputs. | Executable level1 SoC test observes signature, written storage, timed pixels, blanking/sync, and CDC status. |
| `console-demo` | Source-aware keyboard/console/VGA runtime; host uses deterministic sources and target arbitrates nonblocking PS2/UART Set-2 input. | Executable level1 SoC test injects malformed PS/2 input, ownership contention, and alternating complete PS/2/UART events before observing signature, text/color, and final PS2 state. |
| `hello-name` | Minimal `frog/stdio.h` consumer with bounded `%s` input and VGA output. | Executable level1 SoC test runs two SoCs and proves exact `Ada` output through serialized PS/2 and packet-UART input. |
| `hello-name-explicit` | No-include teaching version containing the polling, translation, VGA, line, format, and scan layers while retaining CRT0/linker integration. | Uses the same reusable dual-source SoC test on demand; kept out of the routine regression to avoid duplicating equivalent RTL coverage. |
| `fpga-demo` | Live board-visible UART/VGA math game, line input, LED success chase, continuing heartbeat, and four memory outputs. | Build/reload-capable board acceptance image for packetized CPU-visible application input while debug/load remains available on the same endpoint. |
| `snake-game` | Source-built VGA arena with an inert Enter-start landing page, four direction-correct head/tongue glyphs, animated apples, pixel-balanced relaxed motion, deterministic game state, LED score, and source-agnostic PS/2/packet-UART keyboard controls. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring and the 2:1 row/column timing contract without claiming interaction. |
| `dino-game` | Source-built VGA runner with an inert Enter-start landing page, custom frog/reed glyphs, direct event-level Space handling, deterministic jump/obstacle state, current/best score, LEDs, and source-agnostic PS/2/packet-UART controls. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring and Space/sprite contracts without claiming interaction. |
| `tic-tac-toe` | Source-built two-player VGA match with an Enter-start landing page, scanned names/round count, large multi-row X/O art, alternating turns, scores, result LEDs, and source-agnostic PS/2/packet-UART keyboard controls. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring without claiming interaction. |
| `tetris-game` | Source-built deterministic 10x18 VGA Tetris game with an inert Enter-start landing page, a cyan-on-black dotted cell grid, one seamless filled 16x16 visual block per active or locked logical cell, outlined ghost cells, all tetrominoes, an exact shape preview, bottom-row gap hint, lock-only occupied-cell scoring, level-based gravity, held-key soft drop, release-debounced Space hard drop, and source-agnostic PS/2/packet-UART keyboard controls. The renderer uses direct paired-glyph writes and does not change the classical board, piece, collision, gravity, lock, or clear flow. | Executable level1 SoC test drives serialized packet-UART Set-2 start/movement/rotation/drop taps and checks zero input score, five four-cell locks, a two-line clear, grid/ghost/active rendering, next preview, and live VGA score/level state; hosted checks prove a four-cell piece produces four visible block pairs before and after locking; connected-board acceptance measures complete VGA reads and demonstrates live play. |
| `frog-welcome` | Standalone VGA/LEDR/HEX board demo with switch-selected modes, edge-detected `KEY1`, a six-entry SHARON/HILA/AMICHA plus diagnostic-word sequence, and four memory outputs. | Default build/reload/program selector for the base SOF; hosted tests exercise its state transitions and rendered MMIO/text state without claiming FPGA execution. |

`python tools/build/frog_builder.py -software_image -selector <selector>` builds
the declared artifact set. `-dry_run` validates every manifest source, linker
script, memory map, DV software-test descriptor, and output plan without a
toolchain. `-software_image_sim -selector <selector> -dry_run` is registered for
`c-smoke`, `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`,
`console-demo`, `hello-name`, `hello-name-explicit`, and `tetris-game`. Dry-run validates
DV/SW wiring and reports planned. Non-dry `c-smoke`, `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, `console-demo`, `hello-name`, and
`hello-name-explicit`, and `tetris-game` build and execute
through the reusable SoC harness.

For any registered selector, the FPGA flow consumes all four memory outputs from
that generated manifest. `-mif_reload` requires the same selector's compatible
successful full compile, updates all ten bound RAM MIFs after VGA lane
derivation, and assembles a fresh SOF. This is artifact evidence, not program
behavior or physical-board execution.

## Signatures And Observable Effects

The exact signature values and board/display effects are owned by
`wiki/src/sw/programs.md` and mirrored by each software-test descriptor. A
generated manifest records the four MIF paths plus source, public-header,
selector, linker, canonical-map, and artifact hashes. The
executable SoC tests observe their declared signature and selector effects.
For `c-smoke`, those effects include the console-I/O self-check signature and
final public VGA cells after cursor/clipping exercises.

UART host/control generated-manifest loading remains a separate no-retry packet
operation accepted by Issue #164's 25 MHz physical evidence. The `frog-welcome` image uses
only the existing switch/key/LEDR/HEX/VGA MMIO APIs and leaves UART host/control
available but unnecessary. `fpga-demo` uses the shared source-aware keyboard
adapter over physical PS/2 and packetized application input without halting. Its start/exit menu, multi-digit
question loop, input counters, VGA input/result, heartbeat, and
LEDR success chase are target-owned evidence. `console-demo` consumes only
`frog_keyboard_event_t` in its application loop. The target initializes the
source-aware adapter over the physical PS/2 FIFO and packet-UART input FIFO;
the host substitutes deterministic tri-state sources. The SoC test serializes
both interfaces, including an attempted UART source change during a PS/2 `E0`
event. Snake, Runner, Tic-Tac-Toe, and Tetris first hold on a VGA landing page
until an acknowledged Enter event arrives. They use the same adapter, so PS/2
and acknowledged packet-UART events reach one application input path without SW9
mode switching. Their output remains VGA/LED-backed. This is simulator evidence,
not physical UART or board execution.
The Tetris test accelerates only its polling delay through a descriptor-owned
compile define, then uses the real UART dispatcher/FIFO, keyboard adapter, game
logic, CPU, and VGA text memory. It compares retirement through the initialized
signature and keeps the CPU running while live host reads prove movement, lock,
the deterministic two-line clear, score, level, and next active piece.

The hello-name application sees characters only. Hardware receives and queues
raw Set-2 bytes; the default stdio adapter polls MMIO, owns multi-byte scan-code
sequences, translates key events, and echoes ASCII to VGA. The scanner edits a
bounded local line and copies the accepted word into caller-owned program
memory. The explicit selector lays those same layers out in one source file.

## Validation

`tools.build.test_frog_builder` validates selector, manifest, descriptor,
signature, source, and artifact wiring. Its host C harness executes the finite
demos and directly exercises both non-returning board demos' state helpers
against redirected MMIO/text/font memory. Hosted CI installs the
bare-metal RISC-V toolchain and really builds every selector. A self-hosted
simulator executes all five finite SoC selectors named above. Physical-board
execution remains owned by the FPGA/hardware integration issues.


## Snake Joystick Controls

`snake-game` uses the shared `frog/directional_input.h` software helper on
an FPGA containing joystick support. For the verified 3.3 V DE10-Lite wiring,
centers are approximately X=1350/Y=1360; a 450-count neutral zone and dominant-axis
selection map tilt to WASD directions. Neutral leaves keyboard steering available;
without either direction request, the current heading is retained. A small input
layer chooses the last keyboard direction received in a tick, or the joystick
direction when no keyboard direction arrived. Keyboard wins simultaneous input
for that tick; a held tilt is considered again on the next tick. One shared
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
