# Tool PRD: FROG FPGA Control Center

The FROG FPGA Control Center is a beginner-friendly local application for
understanding and controlling a DE10-Lite without manually assembling UART or
FPGA builder commands. It is a convenience frontend over the authoritative
UART CLI, canonical memory map, software-image registry, and safe builder-owned
FPGA flows.

This page owns user intent. Exact routes, state, safety behavior, and validation
live in [specs.md](specs.md). Shared tool behavior remains governed by
[`wiki/tools/BKM-tools.md`](../BKM-tools.md).

## Users And Goals

- A student can identify a serial port, connect/ping, and immediately understand
  connection, CPU, operation, and error state.
- A developer can halt/resume/reset the CPU, inspect canonical memory/MMIO, and
  see DE10-Lite HEX, LEDR, SW, KEY, VGA color/status, and VGA text state.
- A user can build a registered software selector and choose intentionally
  between UART Load, MIF Reload, Full FPGA Compile, and Program FPGA.
- A learner can press one Play button for a source-built FROG game, then use
  the real CPU/VGA with GUI, PS/2, or optional application-UART controls.
- Optional application-UART output never prevents a game from rendering or
  accepting PS/2 input while SW9 remains in debug mode.
- A CPU application can use the real Issue #184 raw UART terminal without
  translating terminal text into debug writes.
- A failure explains what happened, where it happened, what to try next, and
  that no automatic retry hid the failure.

## Product Principles

1. **One FROG application, shared backends.** The GUI does not own packet CRC,
   response decoding, image parsing, selector registration, SOF selection, or
   vendor programming.
2. **State is visible.** Disconnected, connecting, connected, terminal, busy,
   CPU-running/halted/unknown, success, and error states never depend on reading
   a raw transcript.
3. **Common first, advanced second.** Board, Games, and Program workflows are primary;
   direct memory writes are isolated in the Debug view with side-effect warnings.
4. **Long operations are honest.** Progress uses real acknowledgement counts or
   coarse builder phases. The GUI never invents completion or reliability.
5. **Polling is conservative.** Live Update is explicit, bounded, stoppable,
   single-flight, suspended whenever another operation owns the session, and
   disabled after the first failed poll.
6. **Local and dependency-light.** The UI is served on loopback by Python and
   uses no remote web assets or frontend package manager.

## Primary Views

| View | User outcome |
| --- | --- |
| Board | Best-effort exact 640x480 UART snapshot plus compact six-digit seven-segment, writable LEDR/HEX/VGA color, read-only physical SW/KEY, and scan status state. |
| Games | Friendly Math Challenge, Snake, FROG Runner, and Tic-Tac-Toe cards backed by normal registered software images and the fast MIF-update path. |
| Programs | Registered selector, generated-image readiness, Build Software, and acknowledged UART Load progress. |
| Debug | Explicit CPU controls plus canonical-address memory/MMIO read and warned write forms. |
| FPGA | Clear Full Compile, MIF Reload, and safe Program FPGA cards with distinct effects. |
| Terminal | Raw CPU application byte stream with SW9 mode-switch instructions. |
| Logs | Structured events, recent operations, remediation, and Copy Diagnostics. |

## UART Load And Issue #164

Issue #164 does not block the application architecture or ordinary UART
controls. UART Load uses the existing `load-image` backend exactly and exposes
Halt, region word counts, Reset PC, and Resume progress from real acknowledged
exchanges.

Malformed, CRC, sequence, timeout, transport, and target-status failures stop
immediately. The failed phase/region/word/address is retained when available.
No side-effecting request is retried automatically. A successful attempt proves
only that attempt; the product must not claim sustained physical bulk-load
reliability while #164 remains open.

## Non-Goals

- A second UART protocol, transport implementation, or memory-map parser.
- Arbitrary SOF/MIF programming, direct `quartus_pgm`, or hidden vendor calls.
- Implicitly halting the CPU for direct Debug reads or background polling.
  Explicit Board and VGA actions may perform a visible bounded
  halt/action/resume handoff and must restore execution even after failure.
- Source-level debugging, GDB, disassembly, waveforms, or a full IDE.
- Opaque mentor binaries, the mentor-only LEDR key mailbox, or a resident
  multi-game FPGA/software architecture.
- Aggressive continuous VGA reads or bulk VGA editing while transport
  reliability remains unresolved.
- Saving generated software images, MIFs, SOFs, or reports as source.

## Acceptance

- The local UI launches with `frog-uart-gui`, lists ports, and remains usable
  without hardware.
- Hosted tests use fake transports for connection, state, error, operation,
  terminal, builder-routing, HTTP, and static-asset behavior.
- Existing UART CLI tests remain green.
- Physical acceptance records the exact board, port, selector/artifact, actions,
  observed results, and any #164 failure without retrying it away.
- Physical game acceptance uses the monitor while #164 prevents a reliable
  1,624-word VGA Preview capture; the GUI labels that limitation explicitly.
