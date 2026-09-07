# PS/2

The PS/2 input block synchronizes keyboard pins, decodes standard 11-bit Set-2
frames, preserves complete events in an eight-entry FIFO, and exposes entry and
sticky diagnostic state through the memory subsystem's MMIO bridge. The
diagnostics include raw synchronized-clock activity as well as decoded-frame
errors.

## Purpose And Scope

`ps2_keyboard_rx` owns asynchronous pin synchronization and serial frame
decoding. `ps2_keyboard` owns FIFO ordering, pop/clear behavior, and sticky
diagnostics. `rv_mmio` owns software-visible register access; the PS/2 modules
do not decode CPU addresses.

Receive-only Set-2 input is implemented. Host-to-keyboard commands, transmit,
interrupts, typematic filtering, keyboard layout translation, debounce, and a
partial-frame timeout are outside this subsystem.

## Protocol And Timing

Both external pins are passed through two `clk`-domain synchronizer flops.
`ps2_keyboard_rx` retains one additional synchronized clock sample and consumes
one data bit on each detected high-to-low transition. It also publishes that
one-cycle falling-edge event independently of receive enable. A frame is:

| Bit | Meaning |
| --- | --- |
| 0 | Start, required low. An unexpected high records a frame-error pulse and the receiver remains at the start state. |
| 1-8 | Scan-code byte, least-significant bit first. |
| 9 | Odd parity. The reduction XOR of the data byte and parity bit must be one. |
| 10 | Stop, required high. |

After bit 10, `scan_code_valid` pulses for one `clk` cycle. `scan_code`,
`parity_error`, and `frame_error` describe that complete frame during the same
pulse. A malformed complete frame remains an event so software and DV can
associate its flags with its byte. Disabling reception clears only the partial
receiver state; queued entries and sticky history remain until explicitly
cleared or reset.

## Module Contracts

### `ps2_keyboard_rx`

| Area | Contract |
| --- | --- |
| Interface | Inputs are `clk`, synchronous active-high `rst`, `enable`, `ps2_clk`, and `ps2_data`. Outputs are scan code, one-cycle valid, per-frame parity/frame flags, synchronized falling-clock event, and debug bit count. |
| Expected behavior | Decode the falling-edge frame above. No valid pulse is produced for an invalid start bit. A complete frame always produces one valid pulse, including when its parity or stop check fails. |
| Ordering | Only one frame is assembled at a time; PS/2 clock edges are expected to be slow enough for the synchronizer and falling-edge detector to observe each phase. |

### `ps2_keyboard`

| Area | Contract |
| --- | --- |
| Interface | Inputs are the PS/2 pins, persistent enable, pop request, and typed clear pulses. Output `t_mmio_ps2_status` carries the oldest entry, valid/empty/full/count, sticky errors, and sticky synchronized-clock activity. Debug outputs mirror the receiver frame event and bit count. |
| FIFO | Eight `t_ps2_fifo_entry` elements preserve arrival order. An entry contains frame error, parity error, and the eight-bit scan code. |
| Pop | `pop_entry` removes the oldest entry only when non-empty. Pop while empty is inert. A simultaneous full-FIFO pop and receive accepts the new entry and keeps the count full. |
| Overflow | A receive event while full and without a simultaneous pop drops the newest event and sets `overflow_seen`. Existing queued entries are unchanged. |
| Clear | `clear_fifo` dominates simultaneous pop/receive and resets contents, pointers, and count. `clear_errors` clears sticky errors and clock activity, but a new error or clock edge on that same edge is retained. |

## Flops And State

| Module | State | Reset / implementation |
| --- | --- | --- |
| `ps2_keyboard_rx` | Two pin synchronizer stages plus retained synchronized clock | Direct `always_ff` CDC exception; reset to idle-high. |
| `ps2_keyboard_rx` | Bit count, shifted data, parity sample, scan-code output, valid and error pulses | `DFF_RST`; reset to zero. Disabling clears partial count/data/parity state. |
| `ps2_keyboard` | Eight-entry FIFO memory | `DFF_MEM_RST`; reset/clear to zero. |
| `ps2_keyboard` | Read/write pointers and four-bit count | `DFF_RST`; reset/clear to zero. |
| `ps2_keyboard` | Overflow/parity/frame sticky flags | `DFF_RST`; set by observed events and cleared by reset or `clear_errors`. |
| `ps2_keyboard` | Synchronized clock-activity sticky flag | `DFF_RST`; set by any receiver falling-clock event, including while receive is disabled, and cleared by reset or `clear_errors`. |

## MMIO Relationship

The register behavior is owned jointly with
`wiki/src/rtl/MAS/MAS_memory_subsystem.md`; offsets, masks, reset values, FIFO
depth, and bit fields are canonical in `cfg/memory_map.yaml` and generated into
RTL/software consumers:

- `PS2_DATA[7:0]` scan code, bit 8 parity error, bit 9 frame error. An accepted
  read returns and pops the oldest valid entry; an empty read returns zero.
- `PS2_STATUS` bit 0 valid, bit 1 empty, bit 2 full, bits `[6:3]` count, bit 7
  overflow seen, bit 8 parity error seen, bit 9 frame error seen, and bit 10
  aggregate error seen. Bit 11 is sticky synchronized-clock falling-edge
  activity seen. Bit 11 proves only clock activity at the synchronized FPGA
  input; it does not prove data timing, parity, stop, or a complete frame.
- `PS2_CONTROL` bit 0 persistent enable, bit 1 write-one clear-FIFO pulse, and
  bit 2 write-one clear-diagnostics pulse for sticky errors and clock activity.
  Persistent and pulse side effects occur only when the Q103H request advances.

## Assertions

- Receiver bit count never exceeds 10 and receiver outputs are known.
- A valid complete-frame pulse observes the receiver returned to bit count zero.
- FIFO count never exceeds eight; empty/full flags agree with the count.
- Published typed status and MMIO side-effect controls are known after reset.
- A synchronized clock falling edge sets the activity flag; if it coincides
  with `clear_errors`, the new event remains recorded.
- `rv_mmio` retains its existing Q104H read-response stability assertion and
  read-only register invariant for PS2 data/status writes.

ModelSim ASE compiles but does not evaluate these properties. The directed
testbench procedurally mirrors the important protocol and FIFO invariants.

## Package Dependencies

`rv_pkg` owns `PS2_FIFO_DEPTH`, PS2 MMIO masks/bit positions,
`t_ps2_fifo_entry`, `t_mmio_ps2_status`, and `t_mmio_ps2_pulses`. The modules
consume those definitions instead of declaring local software-visible values.

## DV Hooks

`src/dv/ps2_keyboard/tb/tb_ps2_keyboard_smoke.sv` drives serialized frames with
non-harmonic pin timing and checks sticky raw-clock activity before frame
completion, while receive is disabled, and across independent/same-edge clear
cases. It also checks good/invalid-start decode, empty and occupied
accepted/held reads, every FIFO count, complete order, simultaneous full-FIFO
pop/receive, parity/stop errors, independent and same-edge clear priorities,
low-lane partial writes, read-only writes, queued-state preservation while
disabled, completion/partial-frame disable boundaries, and overflow. Run it with:

```text
python tools/build/frog_builder.py -ps2_smoke
```

`-dry_run` validates the source and command contract without claiming
simulation. The stable level0 label is `ps2-keyboard-smoke`.

## Known Deferrals

- Issue #28 owns CPU/SoC software execution through the connected pin/MMIO path.
- Issue #269 owns the maintained MMIO bring-up diagnostic for physical
  DE10-Lite clock arrival. Actual board observation remains human-run hardware
  evidence and is not established by RTL simulation or Quartus compilation.
- No transmit, command, interrupt, timeout, or hot-plug recovery policy exists.

## Issue #133 CDC Structure

`ps2_keyboard_rx` uses `ps2_clk_meta_Q1H`/`ps2_clk_sync_Q2H` and `ps2_data_meta_Q1H`/`ps2_data_sync_Q2H` as tagged ASYNC_REG two-flop input synchronizers. `ps2_clk_previous_Q3H` consumes only the synchronized clock. The direct sequential block is the documented CDC exception; all receiver/FIFO state remains macro-owned. The structural checker verifies the two-stage form and source exception tag, while `-ps2_smoke` supplies executable behavior coverage because ModelSim ASE does not evaluate the shared SVA macros.


## Canonical Configuration Boundary

The canonical validator proves PS/2 field non-overlap, field-to-mask equality,
readback/write-mask consistency, reset masking, FIFO depth, and MMIO offset
containment. Receive timing, pop/clear priority, CDC, and error behavior remain
owned here and are not generator inputs.
