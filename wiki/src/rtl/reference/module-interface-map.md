# RTL Module Interface Map

## DE10-Lite Wrappers

This map is a quick interface index; behavioral and state ownership lives in
`wiki/src/rtl/MAS/MAS_fpga_wrappers.md`.

| Module | Inputs | Outputs | Clock/reset domain |
| --- | --- | --- | --- |
| `frog_cpu_de10_lite_top` | `MAX10_CLK1_50`, `SW[9:0]`, active-low `KEY[1:0]`, `UART_RXD`, `PS2_CLK`, `PS2_DAT` | `UART_TXD`, `LEDR[9:0]`, `HEX0`-`HEX5`, `VGA_R/G/B[3:0]`, `VGA_HS/VS` | Derives and distributes one 25 MHz SoC clock from the 50 MHz board reference. |
| `frog_de10_25mhz_pll` | `ref_clk_50MHz`, `rst` | `clk_25MHz`, `locked` | Reference-clock wrapper; portable implementation divides by two. |
| `frog_clock_divider` | `clk`, `rst` | `clk_out` | Generated-clock helper, `DIVIDE_BY=2` for DE10-Lite VGA. |
| `rv_button_reset_sync` | `clk`, `async_reset` | `rst` | Async assertion, two-edge synchronous release in destination domain. |

`rv_memory_subsystem` exposes both `rst` and `rst_25MHz`: CPU/debug/MMIO state
uses `rst`, while pixel-domain VGA scanout uses `rst_25MHz`. Testbenches may
drive both from one synchronous test reset; the board top supplies independent
release synchronizers.

## Issue #133 Public Interface Decision Record

The audit records every module with twelve or more ports and whether a typed record is justified. Existing package-owned memory/control/VGA/PS2/UART payload records remain the protocol boundary; clocks, resets, asynchronous pins, RAM ports, and independent narrow controls remain explicit scalars. No interface latency or external port contract changes in this issue.
