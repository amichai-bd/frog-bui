# FPGA Board Wrappers

This page defines the DE10-Lite board-wrapper contract for physical I/O,
clock generation, and synchronized reset release around the FROG platform.

## Purpose

This MAS owns the DE10-Lite integration modules
`frog_cpu_de10_lite_top`, `frog_de10_25mhz_pll`, `frog_clock_divider`, and
`rv_button_reset_sync`. It does not own CPU/platform internals, VGA timing,
Quartus execution, MIF reload, or programming.

## Interface

`frog_cpu_de10_lite_top` exposes the ports listed in
`wiki/src/fpga/de10_lite/board.md` and maps them to `t_fpga_inputs`,
`t_fpga_outputs`, and `t_vga_outputs`. It integrates `rv_cpu`,
`rv_memory_subsystem`, `uart_ctrl`, and `rv_uart_debug_ctrl` at 50 MHz and
supplies a separate 25 MHz VGA clock/reset.

`frog_de10_25mhz_pll(ref_clk_50MHz, rst, clk_25MHz, locked)` is the stable
vendor-neutral clock wrapper interface. `frog_clock_divider(clk, rst, clk_out)`
implements an even integer divider. `rv_button_reset_sync(clk, async_reset,
rst)` provides asynchronous assertion and synchronous release.

## Expected Behavior

- `KEY[0] == 0` resets both domains; pixel reset remains asserted until clock
  lock and two pixel edges.
- Switches pass unchanged; key pressed state is inverted to active-high.
- MMIO LED/HEX fields and VGA fields pass directly to their pins.
- UART debug requests use the existing halt/memory protocol.
- PS/2 pins feed only the existing receive path.

## Flops And State

| Module | State | Reset value and update |
| --- | --- | --- |
| `rv_button_reset_sync` | `reset_meta`, `rst` | Both assert to 1 asynchronously; shift to 0 for two-edge synchronous release. |
| `frog_clock_divider` | `count`, `clk_out` | Zero on reset; count and toggle at the configured half-period. |
| `frog_de10_25mhz_pll` | `lock_meta`, `locked` | Zero on reset; lock becomes true after two clean reference edges. |
| board top | none | Integration wiring only. |

All three stateful helpers use direct `always_ff` exceptions. Reset
synchronization requires an asynchronous sensitivity list, and generated-clock
state cannot use ordinary same-domain macros. No hidden board-top state exists.

## Assertions

Portable project validation checks legal divider configuration, expected top
ports, unique package pins, complete source references, and clock/reset
constraints. Existing subsystem assertions remain active below the top.
Quartus timing/clock checks become Issue #32 evidence.

## Package Dependencies

The top imports `rv_pkg` and `uart_ctrl_pkg`; it does not define duplicate
board or debug records. Helper modules have no package dependency.

## DV Hooks

Portable compile elaborates the board top and helper interfaces. Existing
Level0/Level1 simulation continues to validate CPU/platform behavior with
testbench clocks; board pin and clock constraints are checked structurally.

## Known Deferrals

- #32: builder-owned Quartus synthesis/full compile and optional vendor PLL
  materialization behind the stable wrapper.
- #33: generated MIF binding/reload.
- #34: safe board programming.
- #47: physical board acceptance.

## Issue #133 Direct Sequential Exceptions

The FPGA wrappers retain only source-tagged direct sequential exceptions: `clock` for the portable divide-by-two/PLL wrapper, `cdc` for asynchronous assertion/synchronous reset release, and `elaboration` for the portable divider parameter-validation guard. These are listed in the structural audit and checked by `rtl_structure_check.py`; they do not authorize ordinary board state to bypass the shared macros.
