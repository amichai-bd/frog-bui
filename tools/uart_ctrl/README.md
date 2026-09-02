# uart_ctrl

Python UART host/control protocol and CLI implementation.

Entrypoints:

- `python tools/uart_ctrl/uart_ctrl.py --help`
- `cfg/bin/frog-uart-ctrl --help` on POSIX hosts
- `cfg\bin\frog-uart-ctrl.cmd --help` on Windows
- `cfg/bin/frog-uart-gui` on POSIX hosts
- `cfg\bin\frog-uart-gui.cmd` on Windows

The protocol codec and every `--dry-run` path use only the Python standard
library and never import or open serial hardware. Live commands default to
`--transport auto`, which prefers the installed Windows FTDI D2XX driver and
falls back to pyserial. Install the pinned serial fallback dependency with:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
```

## FPGA Control Center

Launch the local GUI from the repository root:

```text
cfg\bin\frog-uart-gui.cmd
```

From Git Bash use POSIX syntax (not PowerShell `$env:PATH` syntax or Windows
backslashes):

```text
./cfg/bin/frog-uart-gui
```

The wrapper selects `python3`, then `python`, unless `FROG_PYTHON` explicitly
chooses another interpreter.

or:

```text
python tools/uart_ctrl/uart_gui.py
```

The browser application provides Connection, Board, Games, Programs, Debug,
FPGA, Terminal, and Logs views. It uses the same UART planner/codec/transport and
builder-owned FPGA functions as the CLIs; it does not accept an arbitrary SOF,
call Quartus directly, or retry failed writes. Live Update defaults to a
conservative two-second board-MMIO refresh, excludes VGA bulk reads, and pauses
while another operation is active. Its first failed poll stops Live Update and
remains visible without retry. The Board view uses an explicit coherent VGA
snapshot of text RAM, font RAM, and color to render the same 80x30 codepoint,
glyph, and color state as the physical 640x480 text output. See
`wiki/tools/uart-gui/{PRD,specs}.md`.

On Windows the GUI's `Auto (recommended)` software toolchain uses WSL when it
is installed, avoiding a required native RISC-V GCC `PATH`. It also discovers a
complete Quartus Lite install from `PATH`, `FROG_QUARTUS_BIN`,
`QUARTUS_ROOTDIR`, or standard `C:\altera_lite` / `C:\intelFPGA_lite`
locations. This discovery does not call vendor tools directly; all FPGA work
still goes through the builder. The UI reports missing prerequisites and keeps
dependent actions disabled instead of starting a known-doomed operation.

The Games view derives Math Challenge, FROG Snake, FROG Runner, Tic-Tac-Toe,
and Tetris cards from registered software manifests. Pressing Play owns the
complete operation: a connected board uses the accepted no-retry UART image
loader; a disconnected board uses an authenticated MIF-reload fit; and the
first Play performs the one-time full compile itself when no fit exists. Ready
is shown only after deployment, Ping, and CPU-running evidence pass. There is
no resident multi-game SOF or private HEX5 command channel.

Snake accepts WASD/P/R/Q; Runner accepts Space or W plus P/R/Q; Tic-Tac-Toe
accepts names/rounds, 1-9, Backspace, and Enter; Tetris accepts A/D/W/S,
Space/P/R/Q; Math accepts Y/N, digits, Backspace, Enter, and Q. Use a PS/2
keyboard directly, focus the Games laptop controller, use its on-screen
buttons, or submit text through Application Input. All paths produce
acknowledged Set-2 events on the same packet UART. Game output remains
VGA/LED-backed.

Connect a 3.3 V USB-UART adapter with crossed data signals: adapter TX to
DE10-Lite Arduino D0/RX, adapter RX to Arduino D1/TX, and a shared ground. Never
drive 5 V into FPGA IO. SW9 is an ordinary CPU-visible input and has no UART
mode role. The complete pin contract is `wiki/src/fpga/de10_lite/pins.md`.

Board `SW` and `KEY` indicators are read-only views of physical inputs. The VGA
foreground/background control writes the hardware color register; a running
program may replace that application-owned value. Exact VGA Preview requires
1,624 UART host/control words. A malformed response stops the capture immediately and
remains visible to the user; the transport performs no automatic retry.

Hardware-free checks:

```text
python -m unittest tools.uart_ctrl.test_uart_ctrl -v
python tools/uart_ctrl/uart_ctrl.py --json --dry-run ping
python tools/uart_ctrl/uart_ctrl.py --json --dry-run read 0x10000000
```

Application input uses the same packet protocol as host/control and does not
halt the CPU. Send one to four bytes per command:

```text
cfg\bin\frog-uart-ctrl.cmd --port COM4 application-input 0x79 0x65 0x73 0x0d
```

For interactive Windows PowerShell input, keep the same packet endpoint and
type ordinary characters instead:

```text
python tools/uart_ctrl/uart_ctrl.py --port COM5 interactive-input
```

Every character is sent as one acknowledged `APPLICATION_INPUT` packet. Enter
sends `0x0d`, Backspace sends `0x08`, and Ctrl+C ends the host command without
sending a byte. A failed acknowledgement stops immediately; there is no
automatic retry. `q` remains normal application input and reaches the target.

For software that consumes `frog_keyboard_event_t`, send complete PS/2 Set-2
events instead of raw characters:

```text
cfg\bin\frog-uart-ctrl.cmd --port COM4 input-key left --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM4 interactive-keyboard
```

Each make or break event is one acknowledged atomic packet. Extended keys use
`E0` and `E0 F0`; shifted characters order Shift make, key make, key break,
then Shift break. A failure stops without retry, pacing, or a compensating
release. Raw `application-input` and `interactive-input` remain available
for deliberately raw-byte test images. User-facing games including
`fpga-demo` use the shared Set-2 keyboard-event architecture.

The payload is atomically queued in the CPU-visible input FIFO. There is no
SW9 UART mode and no raw terminal transport; ping, debug, load-image, and live
input all use the one physical UART packet endpoint.

Connected-board acceptance covers sustained pings, reversible burst memory
traffic, and three complete no-retry image loads. These commands still add no
link-level retry or duplicate-write workaround.

The copy/paste Windows build, program, play, exit, and debug workflow for the
FROG Math Game is in the
[beginner FPGA command guide](../../wiki/src/fpga/README.md#math-game-beginner-copypaste-guide).

`load-image` sends initialized words over the UART host/control protocol. It is not
the builder-owned Quartus MIF-reload flow. Generated MIFs, images, logs, and
serial captures remain ignored output under `workdir/`.

Recommended runtime software update:

```text
cfg\bin\frog-build.cmd -ip frog_cpu -software_image -selector fpga-demo
cfg\bin\frog-uart-ctrl.cmd --port COM4 load-image --image-manifest workdir\build\software_images\fpga-demo\fpga-demo.image.json
```

This changes CPU-visible memory on an already-running compatible FPGA. It does
not run Quartus, create a SOF, or program FPGA configuration logic over JTAG.
See the [beginner FPGA command guide](../../wiki/src/fpga/README.md) for the
full build/reload/program/UART decision table and flag glossary.
