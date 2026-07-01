# Module Architecture Specification: UART

## TLDR

This page is about Module Architecture Specification: UART. This page define the combined module architecture contract for UART serial, packet, control/status, standalone, and debug-control RTL.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the combined module architecture contract for UART serial,
packet, control/status, standalone, and debug-control RTL.

## Purpose

The UART subsystem owns serial bit timing, packet framing, command/response
decode, and UART-visible control/status behavior. The CPU debug bridge
`rv_uart_debug_ctrl` is listed in the memory subsystem MAS because it translates
debug memory transactions into CPU halt/reset behavior.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `uart_ctrl` | `clk`, `rst`, `uart_rx`, `uart_tx`, MMIO request/response records, and error counters. | Integrates RX, packet decode, MMIO command handling, packet response, and TX. | Controller state uses `DFF_RST_VAL`/`DFF_RST_EN`. | Known packet state, no response without command, stable MMIO request while pending. | `uart_ctrl_pkg::*`; CPU-side bridge later maps to `rv_pkg` debug records. | UART agent/scoreboard and CLI integration tests. | Issues #22-#23. |
| `uart_ctrl_rx` | UART RX pin to byte valid/data/frame error. | Samples serial input using `CLKS_PER_BIT` and reports framing errors. | RX state and bit counters use macros; input synchronizer may be a documented direct `always_ff` exception. | Bit count range, known valid/error. | UART RX state enum. | RX component tests. | Issue #22. |
| `uart_ctrl_tx` | Byte valid/data to ready and UART TX pin. | Serializes bytes with start/stop bits and ready backpressure. | TX state and counters use macros. | Ready/valid stability, bit count range. | UART TX state enum. | TX component tests. | Issue #22. |
| `uart_ctrl_packet_rx` | RX byte stream and frame-error input to command record and error counters. | Parses packet SOF/version/opcode/address/data/byte-enable/status fields. | Packet parser state and counters use macros. | Malformed packet handling, CRC/frame counters known. | `t_uart_ctrl_cmd` and packet constants. | Packet parser tests and malformed-packet tests. | Issues #22-#23. |
| `uart_ctrl_packet_tx` | Response fields/start to busy and UART TX stream. | Serializes response packets with status, sequence, address, data, byte enable, and CRC. | Packet TX state uses macros. | Busy stability and legal status fields. | Packet constants and command/status fields. | Packet TX tests. | Issues #22-#23. |
| `uart_ctrl_cr_mmio` | UART-control MMIO request plus switches/error counters to response and board outputs. | Implements standalone UART-control register responses and demo outputs. | Register state uses macros. | Read-only write handling and known response. | `t_uart_ctrl_mmio_req`, `t_uart_ctrl_mmio_resp`. | MMIO directed tests. | Issue #22. |
| `uart_ctrl_standalone` | UART pins, switches, HEX/LEDR outputs. | Board-facing standalone wrapper for UART control demonstrations. | Integration state should be minimal; submodules own state. | Known outputs after reset. | `uart_ctrl_pkg::*`. | FPGA/demo smoke tests. | Issue #22. |

## Reset And Error Policy

Reset returns all UART state machines to idle, clears transient packet state,
and leaves persistent counters at their specified reset values. Frame, CRC, and
malformed-packet errors must be observable through status/counter paths.
