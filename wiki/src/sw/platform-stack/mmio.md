# MMIO Device API

## Purpose

`src/sw/include/frog/mmio.h` is the public, freestanding software interface to
the platform MMIO aperture. Region and register values originate in
`cfg/memory_map.yaml`; `memory_map.h` mirrors them for C.

## API Contract

`frog_mmio_read32` and `frog_mmio_write32` perform volatile, naturally aligned
32-bit accesses at `FROG_MMIO_BASE + offset`. Device helpers mask values to the
implemented hardware fields: `frog_ledr_write`, `frog_hex_write`,
`frog_switches_read`, and `frog_keys_read`. An out-of-range seven-segment index
is ignored. Callers must not use the generic writer to infer that read-only or
deferred registers accept writes.

The authoritative access, reset, field, and deferred-behavior table is
`wiki/src/rtl/MAS/MAS_memory_subsystem.md` “Board MMIO Register Contract.”

## Validation

`src/sw/runtime/mmio_api_smoke.c` must compile for the freestanding RV32I
target and exercise representative input/output helpers. RTL behavior is
checked by `src/dv/rv_cpu/smoke/tb_mmio_smoke.sv`.
