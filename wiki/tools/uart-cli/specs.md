# Tool Specification: UART CLI

`frog-uart-ctrl` implements the version-1, fixed 16-byte UART host/control protocol in
`wiki/src/rtl/MAS/MAS_uart.md`. The Python codec is hardware-independent;
`--dry-run` validates and prints exact packets, while live commands lazily use
the selected D2XX or pyserial backend and require an explicit port.

`application-input` uses the same packet codec and enqueues bytes for running
CPU software without generating a halt or host-memory request.
`interactive-input` is a Windows PowerShell convenience loop over that same
finite packet operation; it is not another target protocol or UART endpoint.
`input-key` and `interactive-keyboard` add a Set-2 mapping layer while retaining
the same codec, endpoint, acknowledgement, and no-retry policy.

For the beginner workflow and its relationship to Quartus/JTAG, see the
[FPGA Command Guide](../../src/fpga/README.md). UART `load-image` changes the
running CPU-visible memories; it creates no SOF and does not reconfigure FPGA
logic.

## Ownership And Entrypoints

| Path | Contract |
| --- | --- |
| `tools/uart_ctrl/protocol.py` | Opcode/status enums, CRC, request encoding, response validation. No serial dependency. |
| `tools/uart_ctrl/uart_ctrl.py` | Argument parsing, image/MIF planning, live transport, output, and exit policy. |
| `tools/uart_ctrl/d2xx_transport.py` | Lazy Windows FTDI D2XX binding, COM mapping, 1 ms latency, and fixed-packet exchange. |
| `tools/uart_ctrl/test_uart_ctrl.py` | Hosted-safe protocol, image, CLI, JSON, and fake-transport tests. |
| `tools/uart_ctrl/requirements.txt` | Pins the live-only `pyserial` dependency. |
| `cfg/bin/frog-uart-ctrl` | POSIX wrapper. |
| `cfg/bin/frog-uart-ctrl.cmd` | Windows wrapper. |

Direct Python and wrapper forms are equivalent:

```text
python tools/uart_ctrl/uart_ctrl.py <global flags> <command> <command flags>
cfg/bin/frog-uart-ctrl <global flags> <command> <command flags>
```

## Global Flags

| Flag | Default | Behavior |
| --- | --- | --- |
| `--port <name>` | none | Required for live commands; examples are `COM4` and `/dev/ttyUSB0`. |
| `--baud <positive decimal>` | `1000000` | Passed to the selected transport backend. |
| `--transport <auto\|d2xx\|serial>` | `auto` | Auto prefers a supported Windows FTDI D2XX adapter and falls back to pyserial. |
| `--timeout <positive seconds>` | `1.0` | Finite maximum wait for each complete response packet; zero, negative, infinity, and NaN are usage errors. |
| `--json` / `-json` | text | Emits one `frog.uart_cli.v1` JSON envelope for finite commands; incompatible with either unbounded interactive stream. |
| `--dry-run` / `-dry-run` / `-dry_run` | live | Validates inputs/files and emits exact request packets without importing or opening serial; use finite `application-input` or `input-key` rather than an interactive stream. |
| `-h` / `--help` | N/A | Prints commands and flags; exits `0`. |

Global flags precede the command. Numeric command values accept decimal or
Python-style `0x` hexadecimal forms. Addresses are unsigned 32-bit values and
must be word aligned.

## Commands

| Command | Arguments | Packet behavior |
| --- | --- | --- |
| `ping` | none | Sends opcode `0x7f`; response data is the implementation ID. |
| `read` | `<address> [--byte-enable <mask>]` | Sends one opcode `0x00` request. |
| `write` | `<address> <data> [--byte-enable <mask>]` | Sends one opcode `0x01` request. |
| `burst-read` | `<address> <words> [--byte-enable <mask>]` | Sends one opcode `0x02` request for `1..16` words and requires that many responses. |
| `burst-write` | `<address> <data>... [--byte-enable <mask>]` | Sends `1..16` individually acknowledged opcode `0x03` packets at ascending word addresses. |
| `halt` | none | Sends opcode `0x10` and waits for halt acknowledgement. |
| `reset-pc` | none | Sends opcode `0x11`; target may return `halt-required`. |
| `resume` | none | Sends opcode `0x12`. |
| `application-input` | `<byte> [<byte>...]` | Sends opcode `0x20` with one-to-four low-order bytes; no halt. |
| `input-key` | `<key> --action press|release|tap` | Maps one named key to one or two complete Set-2 event packets using opcode `0x20`; no halt. |
| `interactive-input` | none | Reads PowerShell keys and sends one acknowledged opcode `0x20` packet per byte; no halt. |
| `interactive-keyboard` | none | Reads PowerShell keys and sends one acknowledged opcode `0x20` packet per complete Set-2 make/break event; no halt. |
| `load-image` | image inputs below | Sends halt, opcode `0x13` writes, reset-PC, then resume; every packet is acknowledged. |

Memory request byte enables are one byte lane (`0x1`, `0x2`, `0x4`, `0x8`), an
aligned halfword (`0x3`, `0xc`), or all lanes (`0xf`, the default). Memory
read/write operations reject `0x7`. Application input instead requires a
contiguous low-byte mask: `0x1`, `0x3`, `0x7`, or `0xf`.

## Interactive Input

`interactive-input` requires a live port and an interactive Windows PowerShell
console. It opens the existing serial transport once. For every accepted key,
it sends one ordinary `APPLICATION_INPUT` request with address zero, burst
length one, byte enable `0x1`, and the translated byte in data lane zero. The
response must pass the same length, CRC, sequence, status, and echo validation
as finite commands before the tool reads another key.

Key translation is:

- Enter (`CR` or `LF`) sends `0x0d`;
- Backspace (`BS` or `DEL`) sends `0x08`;
- any other single codepoint at or below `0xff` sends that byte;
- a Windows extended-key prefix consumes and ignores its scan-code half; and
- Ctrl+C exits the host loop without sending `0x03`. A scripted caller can
  still send ETX explicitly with `application-input 0x03`.

The tool echoes acknowledged printable ASCII locally for normal PowerShell
editing. It sends `q` to the application; `q` does not close the host command.
The command ends on Ctrl+C or on the first timeout, malformed response, CRC or
sequence failure, non-OK target status, or serial failure. It performs no
automatic retry, delay, extra UART flush, endpoint switch, or CPU halt.
Ctrl+C is a clean exit only while the tool is waiting for the next key. If it
interrupts an in-flight packet before acknowledgement validation completes, the
command fails and reports target acceptance as unknown without retrying.
`--json` and `--dry-run` are usage errors for this unbounded text stream; use
finite `application-input` when either deterministic mode is needed.

## Set-2 Keyboard Input

`input-key` accepts the lowercase names listed by its help, including letters,
number-row keys, punctuation names, whitespace/control keys, Shift/Caps,
left/right Control/Alt, arrows, Home/End, Insert/Delete, and Page Up/Down.
`press` emits make, `release` emits break, and `tap` emits make then break.

Nonextended make and break payloads are `code` and `F0 code`. Extended forms
are `E0 code` and `E0 F0 code`. Each of those complete events is one packet with
a contiguous low-byte enable matching its length. A tap therefore uses two
request/acknowledgement transactions; no packet contains a partial event and no
packet combines make with break.

`interactive-keyboard` opens one live Windows console/serial session. Ordinary
unshifted characters map to key taps. Uppercase and shifted punctuation map to
four complete events in the exact order left-Shift make, key make, key break,
left-Shift break. Supported Windows extended keys map to extended taps. Repeated
keys produce repeated taps. Ctrl+C exits while waiting for a key; an interrupt
during a request reports unknown acceptance.

An unsupported key or character is rejected before its packet is sent. The
first transport/protocol/target failure stops the stream, reports the count of
acknowledged complete events, and performs no retry, delay, pacing, flush, or
compensating release. `--json` and `--dry-run` are invalid for the unbounded
interactive form; finite `input-key` supports both.

Raw `application-input` and `interactive-input` behavior is unchanged. Target
software must choose raw-byte or Set-2 interpretation for its shared UART FIFO;
the tool does not tag bytes with a mode.

## Packet Codec

Application-input uses address zero, burst length one, and contiguous low-byte
enables `0x1`, `0x3`, `0x7`, or `0xf`; the target accepts the full payload or
returns busy without enqueuing a prefix.

Requests and responses are exactly 16 bytes, little-endian. CRC covers bytes
0-13, starts at `0xffff`, uses polynomial `0x1021`, is not reflected, has no
final XOR, and is serialized low byte first. The complete RTL-owned byte table,
opcode IDs, and status IDs remain authoritative in
`wiki/src/rtl/MAS/MAS_uart.md`.

The CLI validates before side effects:

- request field ranges, legal byte enables, word alignment, and burst `1..16`;
- response length, SOF `0x5a`, version `1`, reserved bits, CRC, and sequence;
- every OK response echo: address, byte enable, and remaining burst count must
  match the request/beat; and
- every non-OK target status.

Burst-write and load-image use one request/acknowledgement per word. The burst
field counts down within groups of at most 16 packets. Burst-read uses one
request and validates all returned packets against the request sequence.

## Sequence And Retry Policy

Sequence starts at zero for each CLI invocation and increments modulo 256 for
each request. Every response must echo its request sequence. Multi-response
burst-read packets share the one request sequence. An interactive session uses
one invocation and increments the sequence once per acknowledged packet. A
shifted keyboard character therefore consumes four sequence values.

There are no automatic retries. Timeout, short response, malformed frame, CRC
error, sequence mismatch, serial failure, or non-OK status stops the command.
This prevents a host from silently duplicating side-effecting writes. A caller
may correct the cause and rerun explicitly. If a burst-read beat returns a
malformed or non-OK response, the host reports that response immediately and
does not wait for later beats that the target intentionally will not send.

## Load-Image Inputs And Ordering

Exactly one input style is selected:

1. `--image-manifest <path>` consumes a successful
   `frog.generated_software_image.v1` builder manifest. It reads IMEM, DMEM,
   VGA text, and VGA font base and size from `memory_regions` and resolves the
   MIFs in `memory_outputs`, in that order. Absent optional outputs are skipped, but canonical `memory_map`,
   `memory_map_schema`, `memory_map_sha256`, and exact `memory_regions` metadata
   are mandatory; stale or older manifests fail before transport opens.
   This is the generated output schema; the checked-in selector input uses the
   distinct `frog.software_image.v1` schema documented in
   `wiki/src/sw/platform-stack/software-image-artifacts.md`.
2. `--imem <path>` and/or `--dmem <path>` consume explicit MIFs. `--cfg`
   defaults to `cfg/memory_map.yaml` and supplies each region base/size.

MIFs must declare width 32 with HEX address/data radix. Explicit address/value
entries are transmitted in ascending order within each region.
Builder-generated trailing zero range fills are ignored because UART image
loading sends the explicitly linked contents of `.text`, initialized `.data`,
`.vga_text`, and `.vga_font`, not full-memory clearing. A nonzero range fill is
rejected and must be expanded into explicit words.

All sources, schemas, region bounds, duplicate addresses, alignments, and packet
fields are validated before live transport opens. The live order is:

```text
halt -> load-image word acknowledgements -> reset-pc -> resume
```

Failure stops immediately. In particular, a failed word or reset prevents
resume so the CPU remains halted with a clearly reported partial load.

This flow is not Quartus MIF reload. FPGA reload creates a target-selector SOF
from an explicitly selected compatible fitted design, while safe programming sends an authenticated SOF
to the board over JTAG. Neither operation is performed by `load-image`.

## Transport Dependencies

The serial backend lazily imports `pyserial==3.5` from
`tools/uart_ctrl/requirements.txt`:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
```

Missing dependency, unavailable port, partial write, read failure, and timeout
are distinct operational errors. The timeout is one total deadline per response
packet, including partial reads. Help, parsing, codec tests, MIF planning, JSON,
and dry-run do not import `pyserial` and require no hardware.

On Windows, D2XX lazily loads the installed `ftd2xx.dll`, maps a COM-port name
or FTDI serial number to the adapter, excludes USB-Blaster devices from the
single-UART fallback, selects 8-N-1, configures 64 KiB USB transfers, and keeps
the FTDI latency timer at 1 ms. `auto` falls back only while opening/configuring
the backend; packet or target failures never switch transports or retry.

## JSON Contract

Every successful finite JSON invocation uses this stable envelope:

```json
{
  "schema": "frog.uart_cli.v1",
  "ok": true,
  "command": "read",
  "mode": "dry-run",
  "port": null,
  "baud": 1000000,
  "transport": "auto",
  "transport_used": null,
  "timeout_seconds": 1.0,
  "requests": [
    {
      "sequence": 0,
      "opcode": {"name": "read", "value": 0},
      "address": 268435456,
      "data": 0,
      "byte_enable": 15,
      "burst_length": 1,
      "expected_responses": 1,
      "crc": 0,
      "packet_hex": "a501..."
    }
  ],
  "responses": [],
  "diagnostics": []
}
```

`crc` and `packet_hex` contain the actual computed values; the abbreviated
example is structural. Live response rows include the associated request
opcode plus status name/value, sequence, address, data, byte enable, burst
length, CRC, and raw packet hex.

Operational failures return exit `1` and an error object:

```json
{
  "schema": "frog.uart_cli.v1",
  "ok": false,
  "command": "read",
  "mode": "live",
  "error": {
    "kind": "timeout",
    "message": "timed out ...",
    "remediation": "Check --timeout and the target baud/clock settings, then retry explicitly."
  }
}
```

Argument failures return exit `2` with `kind: usage-error`. Error kinds include
`image-error`, `serial-error`, `timeout`, `protocol-error`, `crc-error`,
`sequence-error`, `target-status-error`, `interactive-input-error`, and
`keyboard-input-error`.

Live serial transport clears stale receive bytes when opening a session and
transmits each 16-byte request as one contiguous write. It does not retry or
duplicate a packet. The configured timeout remains unchanged for the first
response read; only a partial read may shorten the remaining deadline. This
avoids reconfiguring an open Windows COM handle for every normal packet.

## Text Output And Exit Codes

| Exit | Meaning |
| --- | --- |
| `0` | Help, dry-run, or live command succeeded. |
| `1` | Image, serial, timeout, protocol, CRC, sequence, or target-status failure. |
| `2` | Unsupported/missing argument or invalid value. |

Text success begins with `RESULT: PASS` and prints request packet/CRC fields.
Text failure begins with `RESULT: FAIL`, identifies the error kind, and prints
remediation. JSON is intended for agents; text is intended for interactive use.

## Validation

```text
python tools/uart_ctrl/uart_ctrl.py --help
python tools/uart_ctrl/uart_ctrl.py --json --dry-run ping
python tools/uart_ctrl/uart_ctrl.py --json --dry-run read 0x10000000
python tools/uart_ctrl/uart_ctrl.py --json --dry-run application-input 0x1c 0xf0 0x1c 0x75
python tools/uart_ctrl/uart_ctrl.py --json --dry-run input-key left --action tap
python -m unittest tools.uart_ctrl.test_uart_ctrl -v
python -m py_compile tools/uart_ctrl/protocol.py tools/uart_ctrl/uart_ctrl.py tools/uart_ctrl/test_uart_ctrl.py
python tools/build/frog_builder.py -bootstrap -tag local
```

Hosted CI runs the unit tests, ping/read dry-runs, and a `load-image` dry-run
against the real `c-smoke` generated manifest/MIF outputs produced earlier in
the job. Hosted tool changes do not generally require a physical UART; Issue
#184 additionally requires its documented connected-board application-input exchange.


## Canonical Memory-Map Validation

Explicit MIF loading parses the configured canonical YAML through
`tools.build.memory_map`. Generated-manifest loading requires the current
schema/hash and exact canonical region metadata before any live transport
opens. The CLI does not own address defaults or a YAML parser. This remains UART
host writes, not Issue #33 Quartus MIF reload.
