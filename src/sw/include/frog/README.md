# frog

Ownership: public software headers for the freestanding platform.

- `memory_map.h` exposes the software-visible address windows and MMIO offsets.
  It is a consumer of `cfg/memory_map.yaml` (and the matching `rv_pkg.sv`
  mirror), not a second source of truth.

Runtime, device APIs, and program helpers arrive in later workshop issues. See
`wiki/src/sw/BKM-sw.md` and `wiki/project/system-architecture.md`.
