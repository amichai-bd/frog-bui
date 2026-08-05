# MMIO Device API

## Purpose

`src/sw/include/frog/mmio.h` is the public, freestanding software interface to
the platform MMIO aperture. Region and register values originate in
`cfg/memory_map.yaml`; `memory_map.h` mirrors them for C.

## API Contract

`frog_mmio_read32` and `frog_mmio_write32` perform volatile, naturally aligned
32-bit accesses at `FROG_MMIO_BASE + offset`. Device helpers mask values to the
implemented hardware fields: `frog_ledr_write`, `frog_hex_write`,
`frog_switches_read`, `frog_keys_read`, `frog_vga_text_color_write`, and
`frog_vga_status_read`. Writable LED, seven-segment, and VGA color registers
also have masked readback helpers. An out-of-range seven-segment write is
ignored and an out-of-range read returns zero. VGA color arguments are masked
to IRGB nibbles, and status returns only the three documented raster bits.
Callers must not use the generic writer to infer that read-only or deferred
registers accept writes.

`frog/ps2.h` exposes raw reads of `PS2_DATA`, `PS2_STATUS`, and `PS2_CONTROL`
plus the already allocated control-enable bit. It deliberately defines no
valid/FIFO/pop/error interpretation: current RTL returns the deferred data and
status registers as zero, and Issue #27 owns their implemented semantics and a
safe console transport adapter.

The authoritative access, reset, field, and deferred-behavior table is
`wiki/src/rtl/MAS/MAS_memory_subsystem.md` “Board MMIO Register Contract.”

## Validation

`src/sw/runtime/c_smoke.c` calls `frog_mmio_api_smoke` and
`frog_platform_api_smoke`, so the freestanding RV32I image contains
representative LED, HEX, switch, key, VGA color/status, display-memory,
keyboard, and console calls rather than merely linking unused functions. Build it with
`python tools/build/frog_builder.py -software_image -selector c-smoke`.
RTL behavior is checked by
`python tools/build/frog_builder.py -mmio_smoke` and
`python tools/build/frog_builder.py -vga_smoke` on a ModelSim/Questa host.
