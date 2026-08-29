# frog

Ownership: public software headers for the freestanding platform.

- `memory_map.h` exposes the software-visible address windows and MMIO offsets.
  It is a consumer of `cfg/memory_map.yaml` (and the matching `rv_pkg.sv`
  mirror), not a second source of truth.
- `mmio.h` provides volatile 32-bit accessors and masked helpers for LEDs,
  seven-segment displays, switches, keys, and VGA color/status.
- `vga_text.h` defines the 80x30 byte-per-cell text layout and bounded cell,
  fill, clear, and string helpers.
- `vga_font.h` defines the 256-glyph, 8x16 row layout and bounded row/glyph
  helpers; `font_cp437.h` exposes the packed source asset.
- `ps2.h` provides raw and typed PS2 FIFO/MMIO access, distinct control
  read/write masks, enable/clear controls, and per-entry error flags.
- `uart.h` provides blocking and nonblocking CPU application-input byte reads,
  line reads, readiness, and FIFO/error controls.
- `keyboard.h` strictly decodes a deterministic US-ASCII subset of PS/2 Set-2
  input into the source-free `frog_keyboard_event_t` API.
- `keyboard_input.h` arbitrates PS/2 and packet-UART Set-2 sources with explicit
  EMPTY/BYTE/ERROR results, event ownership, and recovery.
- `console_input.h` turns caller-provided nonblocking scancodes into characters
  and projects complete `frog_keyboard_event_t` values into characters. Its
  older state-aware PS2 callback adapter remains available for compatibility.
- `console_io.h` owns the caller-provided VGA cursor, generic character
  callbacks, fixed formatting/scanning subsets, checked 32-bit parsers, and
  bounded line storage.

Formatted stream I/O composes with, but remains separate from, the low-level
UART API. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
