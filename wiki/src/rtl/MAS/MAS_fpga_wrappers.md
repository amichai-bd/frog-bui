# FPGA Board Wrappers

This page defines the DE10-Lite board-wrapper contract for physical I/O,
clock generation, and synchronized reset release around the FROG platform.

## Purpose

This MAS owns the DE10-Lite integration modules
`frog_cpu_de10_lite_top`, `frog_de10_25mhz_pll`, `frog_clock_divider`,
`rv_button_reset_sync`, and the board-only MAX 10 memory realizations
`frog_quartus_imem`, `frog_quartus_dmem`, `frog_quartus_vga_ram`, and its
internal `frog_quartus_vga_lane` helper. It does
not own CPU/platform behavior, VGA raster timing, Quartus execution, post-fit MIF reload optimization, or programming.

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
| `frog_quartus_imem` | Initialized MAX 10 M9K state | `init_file` binds selected IMEM contents; the M9K captures the fetch address on the falling edge and exposes an unregistered output before the next rising-edge decode boundary. The rising-edge debug/data port remains independent. |
| `frog_quartus_dmem` | Initialized MAX 10 M9K state | `init_file` binds selected DMEM contents; rising-edge address/data/write capture provides the held Q104H output. |
| `frog_quartus_vga_lane` | One initialized 8-bit dual-port M9K | One derived byte-lane MIF supplies CPU and pixel access to the same lane. |
| `frog_quartus_vga_ram` | Four initialized byte-lane M9Ks and pixel-lane selector | Rising-edge CPU word access and byte enables share storage with synchronous 25 MHz byte scanout; each lane has its own derived MIF. |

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

- #32 owns the implemented builder-driven synthesis/full compile and the
  board-only block-RAM realizations; a vendor PLL replacement remains optional.
- #33: post-fit memory-node discovery, MIF reload compatibility, and reload optimization.
- #34: safe board programming.
- #47: physical board acceptance.
