# uart_ctrl

Python UART/debug protocol and CLI implementation.

Entrypoints:

- `python tools/uart_ctrl/uart_ctrl.py --help`
- `cfg/bin/frog-uart-ctrl --help` on POSIX hosts
- `cfg\bin\frog-uart-ctrl.cmd --help` on Windows
- `cfg/bin/frog-uart-gui` on POSIX hosts
- `cfg\bin\frog-uart-gui.cmd` on Windows

The protocol codec and every `--dry-run` path use only the Python standard
library and never import or open serial hardware. Live commands lazily import
`pyserial`; install the pinned dependency with:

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

The Games view offers Math Challenge, FROG Snake, FROG Runner, and Tic-Tac-Toe
as normal registered software images. Pressing Play builds the selected image,
reloads its MIFs into an authenticated compatible fitted base, safely programs
the refreshed SOF, and reconnects. A compatible full compile is required once;
subsequent software/game switches avoid a full FPGA compile. There is no resident
multi-game SOF or private HEX5 command channel.
Snake accepts WASD/P/R/Q; Runner accepts Space or W plus P/R/Q; Tic-Tac-Toe
accepts 1-9/R/Q; Math accepts digits and Enter. Use a PS/2 keyboard directly,
or follow the Terminal view's explicit SW9 instructions for raw UART input.
Laptop keys are sent only from the Terminal view's `Send to application` field;
ordinary browser key presses are not game controls. Snake, Runner, and
Tic-Tac-Toe never wait for optional UART output while SW9=0, so their VGA and
PS/2 behavior starts before application-terminal mode is selected.

Connect a 3.3 V USB-UART adapter with crossed data signals: adapter TX to
DE10-Lite Arduino D0/RX, adapter RX to Arduino D1/TX, and a shared ground. Never
drive 5 V into FPGA IO. Keep SW9=0 for connection/debug/load operations. The
Terminal view explains the idle-only transition to SW9=1 and back. The complete
pin contract is `wiki/src/fpga/de10_lite/pins.md`.

Board `SW` and `KEY` indicators are read-only views of physical inputs. The VGA
foreground/background control writes the hardware color register; a running
program may replace that application-owned value. Exact VGA Preview requires
1,624 UART/debug words, so Issue #164
can stop a capture on its first malformed response. Use the physical monitor
for game acceptance until that issue is resolved.

Hardware-free checks:

```text
python -m unittest tools.uart_ctrl.test_uart_ctrl -v
python tools/uart_ctrl/uart_ctrl.py --json --dry-run ping
python tools/uart_ctrl/uart_ctrl.py --json --dry-run read 0x10000000
```

The CPU application terminal is a raw byte stream, deliberately separate from
debug packets. With the serial line idle, set DE10-Lite `SW9=1`, then run:

```text
cfg\bin\frog-uart-ctrl.cmd --port COM4 terminal
```

Typed stdin bytes go directly to CPU MMIO RX and target TX bytes appear on
stdout. Press Ctrl+C to leave. The command emits no halt, memory-write, or
packet-debug operation. Return `SW9=0` while idle before running `ping`,
`load-image`, or another debug command.

The copy/paste Windows build, program, play, exit, and debug workflow for the
FROG Math Game is in the
[beginner FPGA command guide](../../wiki/src/fpga/README.md#math-game-beginner-copypaste-guide).

`load-image` sends initialized words over the UART/debug protocol. It is not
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
