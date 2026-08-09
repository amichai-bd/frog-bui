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
- `ps2.h` provides raw and typed PS2 FIFO/MMIO access, enable/clear controls,
  per-entry error flags, and the nonblocking clean-scancode callback adapter.
- `keyboard.h` translates a deterministic US-ASCII subset of PS/2 Set-2 input.
- `console_input.h` turns caller-provided nonblocking scancodes into characters.

CPU/SoC execution of connected PS2 transport and richer console/display APIs
arrive in later workshop issues. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
