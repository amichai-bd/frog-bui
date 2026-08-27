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
| `console-demo` | Keyboard/console/VGA runtime; host uses deterministic callback input and target uses nonblocking PS2 MMIO. | Executable level1 SoC test injects deterministic serialized Set-2 input and observes recovery, signature, text/color, and final PS2 state. |
| `fpga-demo` | Live board-visible UART/VGA math game, line input, LED success chase, continuing heartbeat, and four memory outputs. | Build/reload-capable board acceptance image for true CPU-visible UART RX/TX; debug/load remains selected separately with SW9=0. |
| `snake-game` | Source-built VGA arena, deterministic game state, LED score, PS/2/raw-UART controls, and four memory outputs. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring without claiming interaction. |
| `dino-game` | Source-built VGA runner, deterministic jump/obstacle state, LED score, PS/2/raw-UART controls, and four memory outputs. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring without claiming interaction. |
| `tic-tac-toe` | Source-built VGA board, deterministic CPU opponent, result LEDs, PS/2/raw-UART controls, and four memory outputs. | Build/reload/program-capable board game; hosted checks prove descriptor/artifact wiring without claiming interaction. |
| `frog-welcome` | Standalone VGA/LEDR/HEX board demo with switch-selected modes, edge-detected `KEY1`, a six-entry SHARON/HILA/AMICHA plus diagnostic-word sequence, and four memory outputs. | Default build/reload/program selector for the base SOF; hosted tests exercise its state transitions and rendered MMIO/text state without claiming FPGA execution. |

`python tools/build/frog_builder.py -software_image -selector <selector>` builds
the declared artifact set. `-dry_run` validates every manifest source, linker
script, memory map, DV software-test descriptor, and output plan without a
toolchain. `-software_image_sim -selector <selector> -dry_run` is registered for
`c-smoke`, `mmio-basic`, `illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo`. Dry-run validates
DV/SW wiring and reports planned. Non-dry `c-smoke`, `mmio-basic`,
`illegal-trap-runtime`, `vga-pixel-smoke`, and `console-demo` build and execute
through the reusable SoC harness.

For any registered selector, the FPGA flow consumes all four memory outputs from
that generated manifest. `-mif_reload -selector <target> -base_selector <base>`
requires an explicitly selected compatible successful full compile, updates all
ten bound RAM MIFs after VGA lane derivation, and assembles a fresh SOF owned by
the target selector. Omitting `-base_selector` preserves the same-selector
default. This is artifact evidence, not program behavior or physical execution.

## Signatures And Observable Effects

The exact signature values and board/display effects are owned by
`wiki/src/sw/programs.md` and mirrored by each software-test descriptor. A
generated manifest records the four MIF paths plus source, public-header,
selector, linker, canonical-map, and artifact hashes. The
executable SoC tests observe their declared signature and selector effects.
For `c-smoke`, those effects include the console-I/O self-check signature and
final public VGA cells after cursor/clipping exercises.

UART/debug generated-manifest loading remains a separate packet operation whose
sustained-traffic reliability is tracked by Issue #164. The `frog-welcome` image uses
only the existing switch/key/LEDR/HEX/VGA MMIO APIs and leaves UART/debug
available but unnecessary. Standalone games use PS/2 or the SW9-selected raw
terminal. Their optional UART messages use `frog_uart_puts_if_active()`, which
rechecks terminal-active status while waiting for each byte; an inactive terminal
or an idle-mode switch must never prevent VGA initialization, the game loop, or
PS/2 input. No resident multi-game selector or debug-MMIO input channel is part
of the application model. The math game's start/exit menu, multi-digit question
loop, RX counters, VGA input/result, UART responses, heartbeat, and LEDR success
chase are target-owned evidence. `console-demo` keeps its deterministic Issue #25 callback stream
for the host build; its RISC-V branch uses Issue #27's state-aware
`frog_console_input_poll_ps2` with `frog_console_input_t` context. The SoC test
serializes Set-2 frames at the public pins; it is simulator evidence, not CPU
UART or board execution.

## Validation

`tools.build.test_frog_builder` validates selector, manifest, descriptor,
signature, source, and artifact wiring. Its host C harness executes the finite
demos and directly exercises the `fpga-demo` and `frog-welcome` state helpers
against redirected MMIO/text/font memory. Hosted CI installs the
bare-metal RISC-V toolchain and really builds every selector, including all
board-facing game sources. A self-hosted
simulator executes all five finite SoC selectors named above. Physical-board
execution remains owned by the FPGA/hardware integration issues.
