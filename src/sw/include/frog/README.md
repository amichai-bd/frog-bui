# frog

Ownership: public software headers for the freestanding platform.

- `memory_map.h` exposes the software-visible address windows and MMIO offsets.
  It is a consumer of `cfg/memory_map.yaml` (and the matching `rv_pkg.sv`
  mirror), not a second source of truth.
- `mmio.h` provides volatile 32-bit accessors and masked helpers for LEDs,
  seven-segment displays, switches, and keys.

Additional runtime and program helpers arrive in later workshop issues. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
