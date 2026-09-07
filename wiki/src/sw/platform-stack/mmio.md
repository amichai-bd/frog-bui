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

`frog/uart.h` exposes the implemented application-input FIFO at offsets
`STATUS`, `CONTROL`, and `RX_DATA`. Status reports ready, count/full, and sticky
rejected-packet overflow. An accepted ready RX-data read pops one byte; an empty
read returns zero. `TX_DATA` is reserved. Control bits are write-one pulses that
clear input or sticky errors. The reserved debug address/data words read zero;
packet debug uses the host-visible host bridge.

`frog/ps2.h` exposes the implemented PS2 FIFO contract. `PS2_DATA[7:0]` is the
oldest scan code, bit 8 is its parity flag, and bit 9 is its frame/stop flag; an
accepted valid read pops that entry. `PS2_STATUS` exposes valid, empty, full,
four-bit count, sticky overflow/parity/frame/aggregate error bits, and a sticky
raw-clock activity bit at bit 11. The activity bit records a synchronized
`PS2_CLK` falling edge independently of receive enable; it does not imply that a
complete frame was received.
`PS2_CONTROL` bit 0 enables receive, while bits 1 and 2 are write-one pulses
that clear FIFO state and sticky errors/activity. The helper preserves enable
when it emits a clear pulse. Software uses `FROG_MMIO_PS2_CONTROL_RD_MASK` (`0x1`) for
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
`python tools/build/frog_builder.py -uart_host_smoke`.


## Canonical Register Metadata

MMIO region bases, register offsets, read/write masks, reset values, access
classes, PS/2 fields, and VGA status bits are canonical in
`cfg/memory_map.yaml`. Software consumes generated `memory_map.h` constants;
`mmio.h` owns typed accessors and behavior but no numeric address table. The
semantic validator rejects out-of-region offsets, collisions, invalid masks,
overlapping fields, and reset values that set reserved bits.

## Analog Joystick

`<frog/mmio.h>` provides `uint32_t frog_joystick_x_read(void)` and
`uint32_t frog_joystick_y_read(void)`. Each performs one volatile read using
generated offsets and masks from `cfg/memory_map.yaml`, returning 0..4095.
They return raw samples without calibration or dead-zone processing. The pair
is not an atomic snapshot. Hardware reset clears readings
until conversions complete. Board scaling and acceptance are in
[the joystick guide](../../fpga/de10_lite/joystick.md).

The host C harness checks every 12-bit value and reserved-bit masking. The
`c-smoke` image uses both accessors and echoes their bytes into HEX1..4;
its SoC test drives independent nonzero axes and checks the echo through host
MMIO, in addition to direct word/byte joystick host reads.

`uint32_t frog_joystick_button_pressed(void)` reads `JOYSTICK_STATUS` once with
volatile semantics and its generated mask. It returns 1 while SW is debounced
pressed and 0 released; reset returns 0 until a held input qualifies. Repeated
reads do not clear the level. Hardware qualifies both edges for 10 ms; software
need not debounce again. The host C harness verifies both levels, reserved-bit
masking, and read side-effect freedom. `c-smoke` echoes the API result into HEX5;
SoC DV verifies it alongside unchanged X/Y echoes and host word/byte status reads.

For high-level direction include `frog/joystick.h` and link `runtime/joystick.c`.
`frog_joystick_direction()` owns analog dead-zone conversion; it does not change
raw reads. The [shared input layer](platform-libraries.md#directional-input-joystick-and-keyboard)
combines keyboard/joystick directions and provides caller-owned button-edge state.
