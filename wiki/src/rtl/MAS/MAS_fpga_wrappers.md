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
`rv_memory_subsystem`, `uart_ctrl`, and `rv_uart_host_ctrl` on one
lock-qualified 25 MHz SoC clock/reset derived from the 50 MHz reference.

`frog_de10_25mhz_pll(ref_clk_50MHz, rst, clk_25MHz, locked)` is the stable
vendor-neutral clock wrapper interface. `frog_clock_divider(clk, rst, clk_out)`
implements an even integer divider. `rv_button_reset_sync(clk, async_reset,
rst)` provides asynchronous assertion and synchronous release.

## Expected Behavior

- `KEY[0] == 0` resets both domains; SoC reset remains asserted until clock
  lock and two SoC-clock edges.
- Switches pass unchanged; key pressed state is inverted to active-high.
- MMIO LED/HEX fields and VGA fields pass directly to their pins.
- One packet controller permanently owns UART RX/TX. Host requests retain the
  existing halt/memory protocol; application-input packets feed the CPU FIFO
  without halt. `SW9` remains only an ordinary CPU-visible switch.
- PS/2 pins feed only the existing receive path.

## Flops And State

| Module | State | Reset value and update |
| --- | --- | --- |
| `rv_button_reset_sync` | `reset_meta`, `rst` | Both assert to 1 asynchronously; shift to 0 for two-edge synchronous release. |
| `frog_clock_divider` | `count`, `clk_out` | Zero on reset; count and toggle at the configured half-period. |
| `frog_de10_25mhz_pll` | `lock_meta`, `locked` | Zero on reset; lock becomes true after two clean reference edges. |
| `frog_quartus_imem` | Initialized MAX 10 M9K state | `init_file` binds selected IMEM contents; the M9K captures the fetch address on the falling edge and exposes an unregistered output before the next rising-edge decode boundary. The rising-edge debug/data port remains independent. |
| `frog_quartus_dmem` | Initialized MAX 10 M9K state | `init_file` binds selected DMEM contents; rising-edge address/data/write capture provides the held Q104H output. |
| `frog_quartus_vga_lane` | One initialized 8-bit dual-port M9K | One derived byte-lane MIF supplies CPU and pixel access to the same lane. |
| `frog_quartus_vga_ram` | Four initialized byte-lane M9Ks and pixel-lane selector | Rising-edge CPU word access and byte enables share storage with synchronous 25 MHz byte scanout; each lane has its own derived MIF. |

Only the clock/reset helpers use tagged direct `always_ff` exceptions: reset
synchronization/CDC require explicit two-flop structures, and generated-clock
state cannot use ordinary same-domain macros. The board-memory helpers use
explicit `altsyncram` RAM primitives instead; `frog_quartus_vga_ram` uses a
shared `DFF` for its pixel-lane selector. No hidden board-top state exists.

## Assertions

Portable project validation checks legal divider configuration, expected top
ports, unique package pins, complete source references, and clock/reset
constraints. Existing subsystem assertions remain active below the top.
The implemented #32 builder flow must retain Quartus timing/clock reports; no source-level check claims that evidence without a real licensed-runner result.

## Package Dependencies

The top imports `rv_pkg` and `uart_ctrl_pkg`; it does not define duplicate
board or debug records. The three Quartus memory helpers consume `rv_pkg`
widths; clock/reset helpers have no package dependency.

## DV Hooks

Portable compile elaborates the board top and helper interfaces. Existing
Level0/Level1 simulation continues to validate CPU/platform behavior with
testbench clocks; board pin and clock constraints are checked structurally.

## Known Deferrals

- #32 implemented the builder-driven synthesis/full compile and board-only
  block-RAM realizations; a vendor PLL replacement remains optional.
- #33: post-fit memory-node discovery, MIF reload compatibility, and reload optimization.
- #34: safe board programming.
- #47: physical board acceptance.

## Issue #133 Direct Sequential Exceptions

The FPGA wrappers retain source-tagged direct sequential exceptions only for `clock` (portable divider/PLL wrapper), `cdc` (asynchronous assertion/synchronous reset release), and `elaboration` (divider parameter guard). The #32 `altsyncram` helpers are the explicitly documented board-RAM exception, while the VGA lane selector uses `DFF`. These cases are listed in the structural audit and checked by `rtl_structure_check.py`; they do not authorize ordinary board state to bypass shared macros.

## Analog Joystick X/Y

`frog_de10_joystick` owns the board-only binding of the generated
`frog_joystick_adc` modular ADC control core. `frog_joystick_sampler` owns
alternating commands and the two retained samples. Neither implements SW/button.
The retrospective implementation/worktree history belongs to
[issue #267's validation record](../../fpga/de10_lite/joystick-validation.md).

The wrapper receives `ref_clk_50MHz`, `rst_ref`, platform `clk` and `rst` and
outputs `joystick_x[11:0]` and `joystick_y[11:0]`. A dedicated ALTPLL C0 derives
10 MHz from the physical 50 MHz reference using multiply 1/divide 5, with a
20,000 ps reference period and a five-bit output bus. The modular core owns
ADC-clock conversion/CDC; its command and response interfaces both use the
25 MHz platform clock. There is no asynchronous multi-bit sample bus between
FROG modules. `rv_button_reset_sync` asserts ADC reset on platform reset or
PLL lock loss and releases it after two platform edges. The CPU stays usable
if the ADC is not locked; readings are zero during that condition.

The sampler drives valid continuously outside reset, selecting channel 1 for
Arduino A0/X and channel 2 for A1/Y. Both packet flags are asserted for each
single-conversion command. `select_y`/`next_select_y` toggles only on accepted
commands. Command fields remain stable under backpressure. Tagged valid
responses update `joystick_x`/`next_joystick_x` or
`joystick_y`/`next_joystick_y`; other channel tags are ignored. All three
ordinary flops use `DFF_RST`, reset to zero, and have no stage suffix because
this is a peripheral interface outside the CPU pipeline. There are no new
direct sequential exceptions. The wrapper reuses the existing reset CDC helper.

Each axis is the latest completed sample; consecutive X/Y MMIO reads are not
an atomic pair. Values are unsigned raw counts with no centering, dead zone,
scaling, interrupt, FIFO, or button semantics. Portable board simulation
returns zero; digital tests inject tagged responses into the sampler and
samples into `t_fpga_inputs`. `FROG_ASSERT_STABLE_WHEN` checks stalled commands
and `FROG_ASSERT_KNOWN` checks samples; directed DV mirrors these invariants
because ModelSim ASE does not execute the assertion macros.

The board top passes the samples through `t_fpga_inputs` into the existing
memory subsystem and both MMIO read paths. FPGA/IP generation, hardware
scaling, and board acceptance are described in
[the joystick guide](../../fpga/de10_lite/joystick.md).

## Joystick Pushbutton

`frog_joystick_button` exposes `(clk, rst, button_n, pressed)` and owns Arduino D2/AB7 input
conditioning. The board top binds `JOYSTICK_SW_N` and passes `pressed` through
`t_fpga_inputs.joystick_pressed`; it never routes this button into reset or ADC.
X/Y sampling and the ADC wrapper remain unchanged.

The two stages `button_meta_Q1H` and `button_sync_Q2H` reset high (released).
They use the same tagged direct `always_ff` CDC exception as the UART/PS2
receivers, with ASYNC_REG plus Quartus synchronizer identification and preserve
attributes. Only stage one consumes the external pin. SDC excepts only the
pin-to-first-stage path; interstage timing remains checked.

`count`/`next_count` and `pressed`/`next_pressed` use `DFF_RST`, reset to zero.
The output changes only after `DEBOUNCE_CYCLES` consecutive synchronized samples
opposite to its current level. Any matching sample clears the count; press and
release are both filtered. The default is 250000 cycles (10 ms at 25 MHz), plus
two synchronization edges. A held button after reset must qualify anew. The
output is a level, not a pulse or sticky event; fast taps may be filtered out.
This peripheral state has no CPU pipeline suffix and no package dependency.

Shared assertions cover positive parameter, counter range, known output and
stability before qualification. MMIO DV checks both edges, near-threshold bounce,
reset while held, ignored CPU/host writes, held responses, and the actual default
250000-cycle delay. Physical acceptance and its limits are recorded in
[the validation record](../../fpga/de10_lite/joystick-validation.md).
See [joystick wiring](../../fpga/de10_lite/joystick.md) for the external 10k pull-up.
