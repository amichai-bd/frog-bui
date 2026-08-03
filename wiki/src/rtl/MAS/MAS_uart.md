# Module Architecture Specification: UART/debug

## Purpose

The UART/debug subsystem owns 8-N-1 serial transport, fixed packet framing,
CRC-16/CCITT checking, command dispatch, deterministic responses, and the
bridge into CPU halt/reset/debug-memory control. USB-Blaster remains the FPGA
programming path; UART is the live control path after an image is running.

## Packet contract

All multi-byte values are little-endian. Requests and responses are 16 bytes.
CRC covers bytes 0 through 13, starts at `0xffff`, and uses polynomial
`0x1021`; CRC low byte is transmitted first.

| Byte | Request | Response |
| --- | --- | --- |
| 0 | SOF `0xa5` | SOF `0x5a` |
| 1 | version `1` | version `1` |
| 2 | opcode | status |
| 3 | sequence | sequence |
| 4-7 | address | address |
| 8-11 | write data | read/diagnostic data |
| 12 | reserved `[7:4]=0`, byte enable `[3:0]` | same |
| 13 | burst words, `1..16` | `1` in this milestone |
| 14-15 | CRC16 | CRC16 |

Commands are read `0x00`, write `0x01`, burst-read `0x02`, burst-write
`0x03`, halt `0x10`, reset-PC `0x11`, resume `0x12`, load-image `0x13`, and
ping `0x7f`. Status values are package-owned and include OK, malformed,
unsupported-version, unknown-opcode, misaligned-address, decode-miss,
read-only-write, illegal-byte-enable, CRC-error, busy, halt-required, and
memory-error.

Ping returns `IMPLEMENTATION_ID`. A CRC/version/malformed request still
produces one diagnostic response carrying the received sequence. Unknown
commands never issue MMIO or debug requests. Read/write addresses must be
word-aligned; legal byte enables are one byte lane, either aligned halfword,
or all lanes. Burst-read performs `burst_len` ascending word reads and emits
one response per word; each response carries the remaining word count. A
burst-write or load-image packet carries one word and its remaining count, so
the host sends one acknowledged packet per beat with ascending addresses; a
count of one is the last beat.

## Module contracts

### `uart_ctrl_rx`

- Interface: asynchronous `uart_rx` to `rx_valid`, `rx_data`, and
  `rx_frame_error`; `CLKS_PER_BIT` sets timing.
- Behavior/state: idle detects a low start bit, samples it at mid-bit, samples
  eight LSB-first data bits, and checks the stop bit. State, clock count, bit
  count, data, and one-cycle valid/error outputs reset to idle/zero and use
  `DFF_RST*`.
- Assertions/DV: count range and known valid. Component coverage owns valid and
  bad-stop frames.

### `uart_ctrl_tx`

- Interface: byte `tx_valid/data`, `tx_ready`, and serial `uart_tx`.
- Behavior/state: accepts only while idle, sends start, eight LSB-first data
  bits, and stop. State/counters/data use `DFF_RST*`; TX resets high/ready.
- Assertions/DV: count range and known ready; the producer holds a byte until
  accepted.

### `uart_ctrl_packet_rx`

- Interface: RX byte/error stream to typed `t_uart_ctrl_cmd`, one-cycle
  `cmd_valid`, and saturating-by-width CRC/frame counters.
- Behavior/state: searches for request SOF, collects 16 bytes, calculates CRC,
  decodes fields, and assigns one deterministic status. Parser state, index,
  bytes, CRC, counters, command, and valid use `DFF_RST*`; reset clears counters
  and partial packets.
- Assertions/DV: index range and known valid. `uart_ctrl_monitor` records every
  decoded transaction and `uart_ctrl_checker` reports field-by-field mismatch.

### `uart_ctrl_packet_tx`

- Interface: response start/status/sequence/address/data/byte-enable to busy
  and serial TX.
- Behavior/state: builds the response packet, including remaining burst count,
  and advances one byte only when
  `uart_ctrl_tx` accepts it. Byte index/sending reset to zero using `DFF_RST`.
- Assertions/DV: known busy and response CRC/field checking.

### `uart_ctrl`

- Interface: serial pins, typed MMIO request/response, typed debug
  request/response, and error counters.
- Behavior/state: validates and dispatches one command at a time, holds the
  selected request stable until ready, then sends a response. Ping is local.
  Burst-read increments the address/decrements the remaining count after each
  completed response packet. Burst-write/load-image acknowledge one data beat
  per request packet so backpressure and error ownership remain deterministic.
- Flops: controller state, active command, response status, and response data
  use `DFF_RST*`; reset issues no request or response.
- Assertions: MMIO request stability while pending and mutual exclusion of
  MMIO/debug requests.

### `uart_ctrl_cr_mmio`

- Interface: typed MMIO request/response, switches/error counts, and
  standalone LEDR/HEX outputs.
- Behavior/state: implements LEDR, HEX low/high, switches, scratch, and status
  registers. Switch writes return read-only-write; unknown addresses return
  decode-miss. Registers and response use `DFF_RST` and reset to zero.
- Assertions/DV: known response and directed register/error coverage.

### `uart_ctrl_standalone`

- Interface: UART pins, switches, LEDR, and HEX0-HEX5.
- Behavior/state: composes `uart_ctrl` and `uart_ctrl_cr_mmio`; submodules own
  all state. CPU-debug commands return unknown-opcode in this wrapper.

## Package dependencies and DV hooks

`uart_ctrl_pkg` owns every UART enum, packet constant, record, legality helper,
and CRC function. `rv_uart_debug_ctrl` additionally consumes `rv_pkg` debug
memory records. Run `python tools/build/frog_builder.py -uart_debug_smoke` for
the executable packet monitor/checker test or add `-dry_run` for hosted-safe
contract validation.

## Known deferrals

Issue #23 owns host CLI packet generation/consumption, timeout/retry policy,
JSON/dry-run behavior, and load-image file iteration. FPGA top/pin wiring stays
with the board integration issue. The protocol, burst sequencing, and CPU
debug-memory/halt/reset bridge are implemented here.
