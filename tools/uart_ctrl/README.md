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
