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
- `uart.h` provides the polling CPU application-terminal API for byte RX/TX,
  strings/lines, readiness, and FIFO/error controls.
- `keyboard.h` translates a deterministic US-ASCII subset of PS/2 Set-2 input.
- `console_input.h` turns caller-provided nonblocking scancodes into characters
  and owns the state-aware PS2 callback adapter. Its context is the caller's
  console state so malformed entries can reset Set-2 translation safely.
- `console_io.h` owns the caller-provided VGA cursor, generic character
  callbacks, fixed formatting/scanning subsets, checked 32-bit parsers, and
  bounded line storage.

Formatted stream I/O composes with, but remains separate from, the low-level
UART API. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
