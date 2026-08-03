# Tool Specification: uart-cli

## TLDR

This page is about Tool Specification: uart-cli. This page define the technical contract for the UART/debug CLI.

This is a technical-specification page: it turns the paired PRD into flags, inputs, outputs, errors, artifacts, and validation expectations.


Purpose: define the technical contract for the UART/debug CLI.

## Contract

The CLI should follow `wiki/tools/BKM-tools.md`: help output, stable exit codes,
clear errors, optional JSON output for agents, and dry-run behavior where a
command would otherwise touch hardware.

## Expected Command Areas

| Area | Contract |
| --- | --- |
| Connection | Select port, baud/config, timeout, and target mode explicitly. |
| Debug actions | Expose supported reset, halt/resume, memory, register, or packet commands as they mature. |
| Output | Provide concise human text and JSON when useful for automation. |
| Failures | Report unsupported selector, timeout, frame/protocol error, or unavailable port before retrying blindly. |

## Wire protocol

The CLI must encode and decode the 16-byte little-endian protocol in
`wiki/src/rtl/MAS/MAS_uart.md`. Public actions map to ping, read, write,
burst-read, burst-write, halt, reset-PC, resume, and load-image opcodes. JSON
output must include sequence, opcode, address, data, byte-enable, burst length,
status name/value, and CRC/frame diagnostics. A non-OK target status is an
operational failure; CRC, malformed, unsupported-version, timeout, and unknown
opcode errors must be distinct and actionable. Hardware-free dry-run prints the
exact packet fields and CRC without opening a serial port.

The command IDs are read `0x00`, write `0x01`, burst-read `0x02`, burst-write
`0x03`, halt `0x10`, reset-PC `0x11`, resume `0x12`, load-image beat `0x13`,
and ping `0x7f`. Status IDs are OK `0x00`, malformed `0x01`, unsupported-version
`0x02`, unknown-opcode `0x03`, misaligned-address `0x04`, decode-miss `0x05`,
read-only-write `0x06`, illegal-byte-enable `0x07`, CRC-error `0x08`, busy
`0x09`, halt-required `0x0a`, and memory-error `0x0b`.

The CLI does not exist in Issue #22. Consequently JSON and dry-run are normative
requirements for Issue #23, not executable evidence in this PR. Load-image must
halt first, emit linked `.text` words at IMEM addresses and initialized data at
DMEM addresses as acknowledged `0x13` packets, request fixed-vector reset-PC,
and resume only after all successful acknowledgements.
