# Tool PRD: UART CLI

`frog-uart-ctrl` is the scriptable host control surface for the FROG
UART/debug protocol. It gives humans and agents deterministic packet commands,
JSON output, hardware-free dry-run, and a safe software-image loading sequence.

This PRD owns user intent. Exact flags, packet fields, JSON envelopes, errors,
and validation live in `wiki/tools/uart-cli/specs.md`.
The [FPGA Command Guide](../../src/fpga/README.md) explains when a user should
choose UART `load-image` instead of full compile, MIF reload, or JTAG program.

## Purpose

The CLI connects a host to the fixed UART/debug protocol in
`wiki/src/rtl/MAS/MAS_uart.md`. A user can inspect or update target memory,
control CPU halt/reset/resume, validate packets without hardware, and load the
initialized regions produced by the builder software-image flow.

## Users

- Developers debugging a FROG target over a local serial port.
- Agents that need stable commands, JSON, exit codes, and remediation text.
- CI jobs that validate arguments, packets, CRCs, and image plans without a
  UART device.

## Goals

- Provide repeatable command-line access to every Issue #22 opcode: `ping`,
  `read`, `write`, `burst-read`, `burst-write`, `halt`, `reset-pc`, `resume`,
  and `load-image`, plus live CPU input through packetized `application-input`.
- Make the exact outgoing packet, sequence, address, data, byte enable, burst
  length, and CRC visible in dry-run and JSON.
- Let a Windows PowerShell user type application characters normally while the
  tool translates each key into the existing acknowledged packet command.
- Let a keyboard-event consumer select named or interactive keys translated to
  complete PS/2 Set-2 make/break events on that same command.
- Let a keyboard-event consumer select named or interactive keys translated to
  complete PS/2 Set-2 make/break events on that same command.
- Stop immediately and actionably on timeout, malformed response, CRC failure,
  sequence/response-echo mismatch, or non-OK target status, including a failed
  beat that terminates a burst read.
- Prevent implicit duplicate writes by performing no automatic retries.
- Validate files and the full load-image plan before opening serial hardware.
- Keep normal hosted tests independent of `pyserial` and board access.

## Primary Workflows

### Validate a command without hardware

```text
frog-uart-ctrl --json --dry-run read 0x10000000
```

The command validates inputs and reports the exact 16-byte request and CRC. It
does not import the serial backend or open a port.

### Run a live command

```text
frog-uart-ctrl --port COM4 --timeout 1.0 --json ping
```

Live use requires the pinned `pyserial` dependency. Success reports both the
request and decoded response; any protocol or target failure returns nonzero.

### Load a builder-generated software image

```text
frog-uart-ctrl --port COM4 load-image \
  --image-manifest workdir/build/software_images/c-smoke/c-smoke.image.json
```

The CLI validates the successful generated manifest and its IMEM, DMEM, VGA
text, and VGA font MIFs, halts the CPU, transmits only explicit initialized MIF
words, resets the PC, and resumes. Each packet must receive an OK
acknowledgement before the next packet is sent.

Explicit MIF inputs are also supported with `--imem`, `--dmem`, and the
checked-in `cfg/memory_map.yaml` region bases.

### Send live CPU application input

```text
frog-uart-ctrl --port COM4 application-input 0x79 0x65 0x73 0x0d
```

The command packetizes one-to-four bytes and atomically queues them for CPU
software. It does not halt the CPU or write target memory. No switch setting is
required before debug commands, `load-image`, or application input.

### Type live CPU application input

```text
python tools/uart_ctrl/uart_ctrl.py --port COM5 interactive-input
```

The text-only PowerShell frontend keeps one serial session open and sends one
ordinary `APPLICATION_INPUT` packet per key, waiting for its acknowledgement
before reading the next key. Enter maps to carriage return and Backspace maps
to `0x08`; Ctrl+C exits locally, while `q` is delivered to the CPU like any
other character. The frontend adds no raw UART transport, retry, delay, or
hardware mode.

### Send source-agnostic keyboard events

```text
frog-uart-ctrl --port COM4 input-key left --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM4 interactive-keyboard
```

Keyboard mode sends Set-2 rather than raw application characters. Every
complete make or break event is one atomically queued `APPLICATION_INPUT`
packet. A tap is make then break; extended releases use `E0 F0 code`. Shifted
characters order left-Shift make, key make, key break, then left-Shift break.
The target application consumes the same `frog_keyboard_event_t` API used by
physical PS/2 input and does not know which source supplied the event.

### Send source-agnostic keyboard events

```text
frog-uart-ctrl --port COM4 input-key left --action tap
python tools/uart_ctrl/uart_ctrl.py --port COM4 interactive-keyboard
```

Keyboard mode sends Set-2 rather than raw application characters. Every
complete make or break event is one atomically queued `APPLICATION_INPUT`
packet. A tap is make then break; extended releases use `E0 F0 code`. Shifted
characters order left-Shift make, key make, key break, then left-Shift break.
The target application consumes the same `frog_keyboard_event_t` API used by
physical PS/2 input and does not know which source supplied the event.

## Safety And Recovery

- Live commands require an explicit `--port`.
- Dry-run has no hardware or serial dependency.
- Load-image validates every source and address before opening the port.
- A failed load stops before reset/resume; the CPU therefore remains halted.
- The CLI never retries automatically. The error identifies whether the user
  should fix an argument, port, timeout, CRC/link, target status, or image.
- Interactive input stops on the first failed acknowledgement rather than
  hiding or resending a character.
- Keyboard input also stops without retry or a compensating release; diagnostics
  report how many complete event packets were acknowledged.
- Keyboard input also stops without retry or a compensating release; diagnostics
  report how many complete event packets were acknowledged.

## Non-Goals

- GUI implementation; the GUI remains a later convenience layer over the same
  backend concepts.
- Quartus MIF reload, synthesis, programming, or full compile. Those remain
  builder-owned FPGA actions; UART `load-image` is a sequence of debug writes.
- Requiring serial hardware or licensed tools in normal hosted CI.

## Acceptance

- Help lists every command and stable global flag.
- Protocol, response, image, CLI, and fake-transport unit tests pass.
- JSON and human output are deterministic and expose actionable failures.
- Dry-run proves the exact packet stream without importing/opening serial.
- Interactive tests prove Enter/Backspace mapping, sequence progression,
  extended-key suppression, one serial open, and failure without retry.
- Keyboard tests prove normal/extended make and break bytes, Shift ordering,
  repeats, exact packet boundaries, and partial-tap failure without retry.
- Keyboard tests prove normal/extended make and break bytes, Shift ordering,
  repeats, exact packet boundaries, and partial-tap failure without retry.
- PRD, technical spec, wrappers, skill guidance, and implementation agree.


## Canonical Map Safety

Both explicit-MIF and generated-manifest image plans are bound to the current
`cfg/memory_map.yaml` model. Missing/stale schema, hash, or region metadata is an
image error before hardware opens. This preserves one address source while
leaving Quartus MIF reload to the Issue #33 builder action.
