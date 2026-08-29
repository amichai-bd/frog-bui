# Tool Specification: UART CLI

`frog-uart-ctrl` implements the version-1, fixed 16-byte UART/debug protocol in
`wiki/src/rtl/MAS/MAS_uart.md`. The Python codec is hardware-independent;
`--dry-run` validates and prints exact packets, while live commands lazily use
the selected serial or Windows D2XX backend and require an explicit port.

`application-input` uses the same packet codec and enqueues bytes for running
CPU software without generating a halt or debug-memory request.
`ps2-input` injects raw Set-2 bytes into the target PS/2 FIFO, while `ps2-type`
translates supported host text into Set-2 make/break bytes before using that
same acknowledged operation.
`interactive-input` is a Windows PowerShell convenience loop over that same
finite packet operation; it is not another target protocol or UART endpoint.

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
| `--transport <serial\|d2xx>` | `serial` | Uses portable pyserial or the low-latency Windows FTDI D2XX driver. |
| `--timeout <positive seconds>` | `1.0` | Finite maximum wait for each complete response packet; zero, negative, infinity, and NaN are usage errors. |
| `--json` / `-json` | text | Emits one `frog.uart_cli.v1` JSON envelope for finite commands; incompatible with the unbounded interactive stream. |
| `--dry-run` / `-dry-run` / `-dry_run` | live | Validates inputs/files and emits exact request packets without importing or opening serial; use finite `application-input` rather than `interactive-input`. |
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
| `interactive-input` | none | Reads PowerShell keys and sends one acknowledged opcode `0x20` packet per byte; no halt. |
| `ps2-input` | `<byte> [<byte>...]` | Sends opcode `0x21` with one-to-four raw low-order Set-2 bytes; no halt. |
| `ps2-type` | `<text> [--enter]` | Encodes supported text as Set-2 make/break bytes, chunks them into acknowledged opcode `0x21` packets, and optionally appends Enter make/break. |
| `load-image` | image inputs below | Sends halt, opcode `0x13` writes, reset-PC, then resume; every packet is acknowledged. |

Memory request byte enables are one byte lane (`0x1`, `0x2`, `0x4`, `0x8`), an
aligned halfword (`0x3`, `0xc`), or all lanes (`0xf`, the default). Memory
read/write operations reject `0x7`. Application and PS/2 input instead require a
contiguous low-byte mask: `0x1`, `0x3`, `0x7`, or `0xf`.

PS/2-input uses address zero and burst length one. The target accepts the full
payload into its existing PS/2 FIFO or returns busy without a partial enqueue.
It returns busy while target software has PS/2 reception disabled. Injected
entries carry no parity/frame error; physical pin reception remains available
and uses the same FIFO and MMIO interface.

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
one invocation and increments the sequence once per acknowledged key packet.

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

This flow is not Quartus MIF reload. FPGA reload creates a new SOF from a
same-selector fitted design, while safe programming sends an authenticated SOF
to the board over JTAG. Neither operation is performed by `load-image`.

## Transport Dependencies

The default serial transport lazily imports `pyserial==3.5` from
`tools/uart_ctrl/requirements.txt`:

```text
python -m pip install -r tools/uart_ctrl/requirements.txt
```

Missing dependency, unavailable port, partial write, read failure, and timeout
are distinct operational errors. The timeout is one total deadline per response
packet, including partial reads. Help, parsing, codec tests, MIF planning, JSON,
and dry-run do not import `pyserial` and require no hardware.

On Windows, `--transport d2xx` loads the installed FTDI `ftd2xx.dll`, maps a
COM-port name or D2XX serial number to the adapter, selects 8-N-1 with no flow
control, and keeps the FTDI latency timer at 1 ms for the open session. It uses
only the FTDI UART adapter and excludes a USB-Blaster when auto-selecting the
sole non-Blaster device. D2XX remains retry-free and uses the same packet codec,
timeouts, response validation, and command plans as the serial backend.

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
  "transport": "serial",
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
`sequence-error`, and `target-status-error`.

Live transport clears stale receive bytes when opening a serial session and
transmits each 16-byte request as one contiguous serial write. It does not retry
a packet or duplicate a write. The configured serial timeout remains unchanged
for the first response read; only a partial read may shorten the remaining
deadline. This avoids reconfiguring an open Windows COM handle for every normal
packet.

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
debug writes, not Issue #33 Quartus MIF reload.
