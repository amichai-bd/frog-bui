# Module Architecture Specification: PS2

## TLDR

This page is about Module Architecture Specification: PS2. This page define the combined module architecture contract for the PS2 keyboard receive and FIFO/status subsystem.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the combined module architecture contract for the PS2 keyboard
receive and FIFO/status subsystem.

## Purpose

The PS2 subsystem owns PS2 serial receive, scan-code event publication, FIFO
status, and sticky error reporting. MMIO register exposure is owned by the
memory subsystem through `rv_mmio`.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ps2_keyboard` | `clk`, `rst`, PS2 pins, enable, clear/pop controls, FIFO/status outputs, and debug scan-code outputs. | Wraps receive events with FIFO storage, sticky error bits, pop behavior, and status publication. | FIFO/state flops use macros or a documented memory-array exception; sticky errors use `DFF_RST_EN`. | FIFO count range, no pop when empty unless defined, known status outputs. | `t_mmio_ps2_status` and `t_mmio_ps2_pulses` once integrated through MMIO. | Keyboard component tests and MMIO status tests. | Issue #27. |
| `ps2_keyboard_rx` | `clk`, `rst`, PS2 pins to scan-code valid/data, parity error, frame error, and bit-count debug. | Samples PS2 clock/data, assembles scan-code frames, validates parity and stop bit. | Input synchronizers may use documented direct `always_ff`; bit counter/state use macros. | Bit count range, valid pulse known, parity/frame errors known. | No required package dependency unless later PS2 package is introduced. | Protocol monitor and malformed-frame tests. | Issue #27. |

## Reset And Error Policy

Reset clears receive state, FIFO state, and sticky error flags. `clear_fifo`
and `clear_errors` are explicit controls from MMIO; they must not hide protocol
errors from DV before the status path can observe them.
