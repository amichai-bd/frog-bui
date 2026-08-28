# uart_ctrl

Python UART/debug protocol and CLI implementation.

Entrypoints:

- `python tools/uart_ctrl/uart_ctrl.py --help`
- `cfg/bin/frog-uart-ctrl --help` on POSIX hosts
- `cfg\bin\frog-uart-ctrl.cmd --help` on Windows

The protocol codec and every `--dry-run` path use only the Python standard
library and never import or open serial hardware. Live commands lazily import
`pyserial`; install the pinned dependency with:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
```

Hardware-free checks:

```text
python -m unittest tools.uart_ctrl.test_uart_ctrl -v
python tools/uart_ctrl/uart_ctrl.py --json --dry-run ping
python tools/uart_ctrl/uart_ctrl.py --json --dry-run read 0x10000000
```

Application input uses the same packet protocol as debug/control and does not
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
release. Raw `application-input` and `interactive-input` remain unchanged for
raw-byte consumers such as `fpga-demo`.

The payload is atomically queued in the CPU-visible input FIFO. There is no
SW9 UART mode and no raw terminal transport; ping, debug, load-image, and live
input all use the one physical UART packet endpoint.

Issue #164 still tracks intermittent physical UART acceptance. These commands
add no link-level workaround and host/simulation tests do not substitute for a
reliable connected-board result.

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
