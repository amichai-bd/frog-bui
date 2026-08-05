# frog

Ownership: public software headers for the freestanding platform.

- `memory_map.h` exposes the software-visible address windows and MMIO offsets.
  It is a consumer of `cfg/memory_map.yaml` (and the matching `rv_pkg.sv`
  mirror), not a second source of truth.
- `mmio.h` provides volatile 32-bit accessors and masked helpers for LEDs,
  seven-segment displays, switches, keys, and VGA color/status.
- `vga_text.h` defines the 80x30 byte-per-cell text layout and cell-address
  helper.
- `vga_font.h` defines the 256-glyph, 8x16 row layout and exports the packed
  CP437 font table used to initialize `.vga_font`.

Additional runtime and program helpers arrive in later workshop issues. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
