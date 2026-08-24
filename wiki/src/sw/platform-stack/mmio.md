# MMIO Device API

## Purpose

`src/sw/include/frog/mmio.h` is the public, freestanding software interface to
the platform MMIO aperture. Region and register values originate in
`cfg/memory_map.yaml`; the generated `memory_map.h` exposes them to C.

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

`frog/uart.h` exposes the implemented application terminal at offsets
`STATUS`, `CONTROL`, `RX_DATA`, and `TX_DATA`. Status reports active/ready/busy,
RX count/full, and sticky RX overflow/frame/TX-reject flags. An accepted ready
RX-data read pops one byte; an empty read returns zero. A byte-lane-zero TX-data
write is accepted only while ready. Control bits are write-one pulses that clear
RX or sticky errors. The reserved debug address/data words read zero; packet
debug uses a separate bridge.

`frog/ps2.h` exposes the implemented PS2 FIFO contract. `PS2_DATA[7:0]` is the
oldest scan code, bit 8 is its parity flag, and bit 9 is its frame/stop flag; an
accepted valid read pops that entry. `PS2_STATUS` exposes valid, empty, full,
four-bit count, and sticky overflow/parity/frame/aggregate error bits.
`PS2_CONTROL` bit 0 enables receive, while bits 1 and 2 are write-one pulses
that clear FIFO state and sticky errors. The helper preserves enable when it
emits a clear pulse. Software uses `FROG_MMIO_PS2_CONTROL_RD_MASK` (`0x1`) for
readback and `FROG_MMIO_PS2_CONTROL_WR_MASK` (`0x7`) for writes, matching the
canonical YAML and generated package constants. Reserved bits read zero.

The authoritative access, reset, field, and deferred-behavior table is
`wiki/src/rtl/MAS/MAS_memory_subsystem.md` “Board MMIO Register Contract.”

## Validation

`src/sw/runtime/c_smoke.c` calls `frog_mmio_api_smoke` and
`frog_platform_api_smoke`, so the freestanding RV32I image contains
representative LED, HEX, switch, key, UART status/control, VGA color/status, display-memory,
keyboard, and console calls rather than merely linking unused functions. Build it with
`python tools/build/frog_builder.py -software_image -selector c-smoke`.
RTL behavior is checked by
`python tools/build/frog_builder.py -mmio_smoke` and
`python tools/build/frog_builder.py -vga_smoke` on a ModelSim/Questa host.
Connected PS2 register behavior is checked by
`python tools/build/frog_builder.py -ps2_smoke`.
Connected UART register and serial behavior is checked by
`python tools/build/frog_builder.py -uart_debug_smoke`.


## Canonical Register Metadata

MMIO region bases, register offsets, read/write masks, reset values, access
classes, PS/2 fields, and VGA status bits are canonical in
`cfg/memory_map.yaml`. Software consumes generated `memory_map.h` constants;
`mmio.h` owns typed accessors and behavior but no numeric address table. The
semantic validator rejects out-of-region offsets, collisions, invalid masks,
overlapping fields, and reset values that set reserved bits.
