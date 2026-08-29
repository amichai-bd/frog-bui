# UART and Debug

This page defines the UART transport, packet protocol, CPU debug bridge, and
CPU-visible application-input contract used by FROG.

## Purpose

The UART/debug subsystem owns 8-N-1 serial transport, fixed packet framing,
CRC-16/CCITT checking, command dispatch, deterministic responses, and the
bridge into CPU halt/reset/debug-memory control. USB-Blaster remains the FPGA
programming path; UART is the live control path after an image is running.

The DE10-Lite wrapper permanently gives the single physical UART pair to one
packet endpoint. `SW9` is an ordinary CPU-visible switch and has no UART
function. Debug/control and live application input are distinguished by packet
opcode, never by a hardware mode or UART mux.

The serial format is 8-N-1, LSB first. `CLKS_PER_BIT` defaults to 217; this is
exactly 1 Mbaud for a 25 MHz clock. The
integrator must choose the parameter for the actual clock/baud pair. RX uses a
two-flop synchronizer, validates start at mid-bit, then samples data/stop at
one-bit intervals. Reset abandons an RX/TX byte; TX returns idle high.

## Packet contract

All multi-byte values are little-endian. Requests and responses are 16 bytes.
CRC covers bytes 0 through 13, starts at `0xffff`, and uses polynomial
`0x1021`; input and result are not reflected, final XOR is `0x0000`, and the
CRC low byte is transmitted first.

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
`0x03`, halt `0x10`, reset-PC `0x11`, resume `0x12`, load-image `0x13`,
application-input `0x20`, PS/2-input `0x21`, and ping `0x7f`. Status values are package-owned and include OK, malformed,
unsupported-version, unknown-opcode, misaligned-address, decode-miss,
read-only-write, illegal-byte-enable, CRC-error, busy, halt-required, and
memory-error.

Ping returns `IMPLEMENTATION_ID`. Unknown wire opcodes decode to the explicit
`UART_CTRL_CMD_RESERVED` value and return unknown-opcode. A CRC/version/malformed request still
produces one diagnostic response carrying the received sequence. Unknown
commands never issue MMIO or debug requests. Read/write addresses must be
word-aligned; legal byte enables are one byte lane, either aligned halfword,
or all lanes. Burst-read performs `burst_len` ascending word reads and emits
one response per word; each response carries the remaining word count. A
burst-write or load-image packet carries one word and its remaining count, so
the host sends one acknowledged packet per beat with ascending addresses; a
count of one is the last beat.

Burst length is a count of 32-bit word beats, never bytes. Zero and values
above 16 are malformed. Each successful beat advances the address by four;
all accesses are word-address aligned, while byte enables select the written
lanes within that word. Burst reads return responses in ascending-address
order and stop on the first failed beat. Burst write and load-image are host
sequences of individually acknowledged packets, so a failed beat ends the
host sequence. Each beat is decoded independently at region boundaries.

Application-input and PS/2-input require address zero, burst length one, and a contiguous
low-byte enable of `0x1`, `0x3`, `0x7`, or `0xf`. Enabled bytes from data lanes
zero through three are consumed in order as one atomic operation. Application
input targets its dedicated 16-byte CPU FIFO. PS/2-input targets the existing
eight-entry PS/2 FIFO as clean Set-2 entries with parity/frame flags clear.
Insufficient destination capacity returns busy and enqueues none of the bytes.
PS/2-input also returns busy while PS/2 reception is disabled, making software
ownership of an input session the acceptance gate. Neither command requests or
requires CPU halt.

## Module contracts

### `uart_ctrl_rx`

- Interface: asynchronous `uart_rx` to `rx_valid`, `rx_data`, and
  `rx_frame_error`; `CLKS_PER_BIT` sets timing.
- Behavior/state: idle detects a low start bit, then majority-votes three
  samples spread around the center of the start, eight LSB-first data, and stop
  bits. One disturbed sample cannot change the decoded bit. State, clock count,
  bit count, sample count, data, and one-cycle valid/error outputs reset to
  idle/zero and use `DFF_RST*`.
- Assertions/DV: clock/sample count ranges and known valid. Component coverage
  owns valid and bad-stop frames.

### `uart_ctrl_tx`

- Interface: byte `tx_valid/data`, `tx_ready`, and serial `uart_tx`.
- Behavior/state: accepts only while idle, sends start, eight LSB-first data
  bits, and stop. State/counters/data use `DFF_RST*`; TX resets high/ready.
- Assertions/DV: count range and known ready; the producer holds a byte until
  accepted.

### `uart_application_input`

- Interface: typed packet payload/response and typed
  `t_uart_application_input_req/status` records connecting CPU MMIO.
- Behavior/state: buffers 16 bytes in FIFO order, atomically accepts one to four
  packet bytes, pops one byte only for an accepted RX-data read, and records a
  sticky overflow when a complete packet is rejected for capacity. Control
  pulses clear the FIFO or sticky error; a newly rejected full-FIFO packet
  dominates a simultaneous sticky-error clear so the new event remains visible.
- Assertions/DV: FIFO count range and known status. The UART smoke covers packet
  routing, FIFO ordering, atomic overflow rejection, same-cycle new-error-over-
  clear priority, error clear, and proves malformed/debug packets cannot enqueue
  application data.

### `uart_ctrl_packet_rx`

- Interface: RX byte/error stream to typed `t_uart_ctrl_cmd`, one-cycle
  `cmd_valid`, and saturating-by-width CRC/frame counters.
- Behavior/state: searches for request SOF, collects 16 bytes, calculates CRC,
  decodes fields, and assigns one deterministic status. A partial packet with
  no next byte for `PACKET_TIMEOUT_CLKS` or a framed-byte error becomes one
  malformed command; CRC or format errors never reach a side-effecting backend.
  The integrated default is 384 UART bit periods (384 us at 1 Mbaud), allowing
  ordinary USB-UART delivery gaps while still recovering abandoned packets.
  Parser state, index, bytes, CRC, timeout, counters, command, and valid use
  `DFF_RST*`; reset clears counters and partial packets.
- Assertions/DV: index/timeout range and known valid. `uart_ctrl_monitor`
  independently reconstructs expected commands from raw bytes with its own CRC.

### `uart_ctrl_packet_tx`

- Interface: response start and packed `t_uart_ctrl_resp` to busy and serial TX.
- Behavior/state: builds the response packet, including remaining burst count,
  and advances one byte only when
  `uart_ctrl_tx` accepts it. Busy remains asserted through the final physical
  stop bit. Byte index/sending reset to zero using `DFF_RST`.
- Assertions/DV: known busy and response CRC/field checking.

### `uart_ctrl`

- Interface: serial pins, typed MMIO, debug, application-input, and PS/2-input
  request/response records, plus error counters.
- Behavior/state: validates and dispatches one command at a time, holds the
  selected request stable until ready, then sends a response. Ping is local.
  Burst-read increments the address/decrements the remaining count after each
  completed response packet. Burst-write/load-image acknowledge one data beat
  per request packet so backpressure and error ownership remain deterministic.
- Flops: controller state, active command, response status, and response data
  use `DFF_RST*`; reset issues no request or response.
- Assertions: MMIO request stability while pending and mutual exclusion of
  MMIO/debug/application-input/PS2-input requests.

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
and CRC function. Opcode-class and byte-enable legality helpers preserve their
exact enumerated sets using equality logic accepted by the builder-owned
Quartus synthesis flow. `rv_uart_debug_ctrl` additionally consumes `rv_pkg` debug
memory records. Run `python tools/build/frog_builder.py -uart_debug_smoke` for
the executable packet monitor/checker test or add `-dry_run` for hosted-safe
contract validation.

### `rv_uart_debug_ctrl`

- Interface: packed `t_uart_ctrl_debug_req/resp`, `t_debug_mem_req/resp`, and
  CPU halt request/ack plus the fixed-vector PC-reset pulse.
- Behavior/state: IDLE latches one request; WAIT_HALT waits for confirmed CPU
  quiescence; ISSUE_MEMORY emits exactly one request cycle; WAIT_MEMORY waits
  for DONE/ERROR; RESPOND emits one ready cycle. Halt stays requested until
  resume. Reset-PC and memory operations return halt-required without `halt_ack`.
- Flops/reset: state, active request, response, halt request, and reset-PC pulse
  reset to idle/zero. Assertions forbid memory/reset-PC without halt, require a
  one-cycle memory issue, and require stable request fields during issue.

## Software image loading

`load-image` is not a file parser or autonomous hardware transfer engine. It is
a host-side series of halt-qualified, individually acknowledged 32-bit debug
writes. Addresses in the IMEM window write `rv_imem`; addresses in the DMEM
window write `rv_dmem_ram`; other decoded regions follow normal memory/MMIO
rules. A host places `.text` at linked IMEM addresses and initialized data at
linked DMEM addresses. BSS initialization remains software/host policy.

The instruction-fetch port reads the same `rv_imem` storage, so a connected
system can execute newly written instructions after resume. The bridge refuses
loads until confirmed halt, preventing fetch of a partially loaded image.
Reset-PC ignores packet address and pulses the CPU back to fixed `RV_RESET_PC`;
resume merely removes halt. The DE10-Lite top keeps this bridge, CPU, memory,
and application-input FIFO connected through the same packet dispatcher at all
times.

## Known deferrals

Packet CLI/load-image, board wiring, and transport-independent formatted C I/O
are implemented. Issue #180 may add host key mapping and feed resulting PS/2
Set-2 bytes through application-input; it requires no hardware UART mux.

Issue #164 remains the separate sustained packet-traffic reliability
investigation. Its recorded evidence shows sparse commands and short reads and
writes working, while a no-retry 256-packet ping run lost or malformed a
minority of requests. This architecture correction does not change packet
sampling, add a workaround, or claim the 1193-word load target.

## Issue #133 CDC Structure

`uart_ctrl_rx` samples its asynchronous pin through `uart_rx_meta_Q1H`/`uart_rx_sync_Q2H`, both marked `ASYNC_REG = "TRUE"` and kept free of intervening combinational logic. This tagged CDC exception is separate from macro-owned receive state; its reset and bit-rate behavior are unchanged. The structural checker and `-uart_debug_smoke` provide source and executable closure respectively.
