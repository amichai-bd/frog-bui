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

- A Windows learner can double-click one clearly named file in the repository
  root to open the Control Center without first entering PowerShell commands.
- A student can identify a serial port, connect/ping, and immediately understand
  connection, CPU, operation, and error state.
- A developer can halt/resume/reset the CPU, inspect canonical memory/MMIO, and
  see DE10-Lite HEX, LEDR, SW, KEY, VGA color/status, and VGA text state.
- A user can build a registered software selector and choose intentionally
  between UART Load, MIF Reload, Full FPGA Compile, and Program FPGA.
- A learner can press one Play button for a source-built FROG game, then use
  the real CPU/VGA with physical PS/2 or packetized GUI keyboard controls.
- GUI text maps to acknowledged Set-2 events on the existing packet UART; it
  neither halts the CPU nor becomes a host memory write.
- Game output remains VGA/LED-backed and no SW9 UART mode switch is required.
- A failure explains what happened, where it happened, what to try next, and
  that no automatic retry hid the failure.

## Product Principles

1. **One FROG application, shared backends.** The GUI does not own packet CRC,
   response decoding, image parsing, selector registration, SOF selection, or
   vendor programming.
2. **State is visible.** Disconnected, connecting, connected, busy,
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
| Board | Best-effort 640x480 UART snapshot plus compact six-digit seven-segment, writable LEDR/HEX/VGA color, read-only physical SW/KEY, and scan status state. |
| Games | Friendly Math Challenge, Snake, FROG Runner, Tic-Tac-Toe, and Tetris cards derived from registered software manifests, with one-click deployment and focused laptop controls. |
| Programs | Registered selector, generated-image readiness, Build Software, and acknowledged UART Load progress. |
| Debug | Explicit CPU controls plus canonical-address memory/MMIO read and warned write forms. |
| FPGA | Clear Full Compile, MIF Reload, and safe Program FPGA cards with distinct effects. |
| Application Input | Submitted text mapped to acknowledged Set-2 events on the connected packet UART. |
| Logs | Structured events, recent operations, remediation, and Copy Diagnostics. |

## Fast UART Load

UART Load uses the existing `load-image` backend exactly and exposes
Halt, region word counts, Reset PC, and Resume progress from real acknowledged
exchanges.

Malformed, CRC, sequence, timeout, transport, and target-status failures stop
immediately. The failed phase/region/word/address is retained when available.
No side-effecting request is retried automatically. The GUI uses the shared
`auto`/D2XX/serial resolver, reports the actual backend, and defaults to the
validated 1 Mbaud board rate.

## Non-Goals

- A second UART protocol, transport implementation, or memory-map parser.
- Arbitrary SOF/MIF programming, direct `quartus_pgm`, or hidden vendor calls.
- Implicitly halting the CPU for direct host reads or background polling.
  Explicit Board and VGA actions may perform a visible bounded
  halt/action/resume handoff and must restore execution even after failure.
- Source-level debugging, GDB, disassembly, waveforms, or a full IDE.
- Opaque mentor binaries, the mentor-only LEDR key mailbox, or a resident
  multi-game FPGA/software architecture.
- Aggressive continuous VGA reads or bulk VGA editing.
- Saving generated software images, MIFs, SOFs, or reports as source.

## Acceptance

- The checked-in Windows `run_gui.cmd` convenience entry point delegates to the
  authoritative launcher, works independently of the caller's current
  directory, forwards optional GUI flags, and keeps startup failures visible.
- The local UI launches with `frog-uart-gui`, lists ports, and remains usable
  without hardware.
- Hosted tests use fake transports for connection, state, error, operation,
  application input, builder-routing, HTTP, and static-asset behavior.
- Existing UART CLI tests remain green.
- Physical acceptance records the exact board, port, selected/actual transport,
  selector/artifact, actions, timings, and any failure without retrying it away.


Game controls must accept English letter keys even when the laptop has a
non-English keyboard layout active. Clicking the visibly labeled controller
must activate it predictably, including after a temporary busy/disabled state.
Keep browser form editing independent of game controls. Tic-Tac-Toe supports
single-character marks and an optional joystick board cursor alongside its
existing keyboard name entry and cell selection.
