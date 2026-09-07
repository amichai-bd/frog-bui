# DE10-Lite Clocks And Reset

## Clock Domains

| Domain | Source | Frequency | Consumers |
| --- | --- | ---: | --- |
| Board reference | `MAX10_CLK1_50` | 50 MHz | Divide-by-two SoC wrapper, lock generation, and ADC PLL. |
| ADC conversion | Dedicated ALTPLL C0 | 10 MHz | Modular ADC hard block. |
| SoC | `frog_de10_25mhz_pll.clk_25MHz` | 25 MHz | CPU, memory/MMIO, UART host/control, PS/2 receive, and VGA. |

`frog_de10_25mhz_pll` is the stable wrapper boundary. Issue #31 provides a
portable divide-by-two implementation and lock contract so RTL/static
validation is vendor-independent. Issue #32 may materialize a vendor PLL behind
the same ports during builder-owned Quartus flow; it must preserve 25 MHz output
and lock/reset behavior. The clock is never gated for ordinary operation.

The SDC declares the 20 ns reference clock and divide-by-two generated SoC
clock. The builder rejects full compiles with negative timing slack.

## Reset Policy

`KEY[0]` is electrically active-low and the board supplies a debounced button.
Pressing it asynchronously asserts reset. `rv_button_reset_sync` releases reset
only after two rising edges in its destination domain:

- the reference-domain reset releases on `MAX10_CLK1_50` and controls the
  clock wrapper;
- the shared SoC reset releases on `clk_25MHz` only after the clock wrapper
  reports `locked`.

The synchronizer's direct `always_ff @(posedge clk or posedge async_reset)` is
a documented macro exception because asynchronous reset assertion is the module
contract. The clock divider and portable lock state are also direct
`always_ff` exceptions because they create/qualify the destination clock.

`KEY[1]` does not affect reset. It is normalized to an active-high pressed bit
for MMIO software along with `KEY[0]`.

## CDC Assumptions

- PS/2 pins are asynchronous and use the existing two-flop input synchronizers.
- UART RX is asynchronous and sampled by `uart_ctrl_rx` at the configured bit
  rate.
- VGA text/font storage retains its dual-port interface, with both ports driven
  by the shared 25 MHz SoC clock on this board.
- Reset deassertion is synchronized independently for the 50 MHz clock wrapper
  and shared 25 MHz SoC domain.

## Issue #133 Checked CDC Naming

Wrapper reset release is the tagged direct CDC exception. Pixel/CPU VGA color and status crossings, PS2 inputs, and UART RX use named `_meta_Q1H` to `_sync_Q2H` two-flop forms with `ASYNC_REG` attributes where supported. The source checker verifies topology and documentation; full Quartus CDC/report evidence remains a self-hosted #32 responsibility.

## ADC Clock

`frog_de10_joystick` additionally consumes the 50 MHz reference and derives
10 MHz through dedicated ALTPLL C0. `derive_pll_clocks` constrains this clock.
The vendor core owns conversion-clock CDC; commands, responses and retained
X/Y samples all use the existing 25 MHz SoC domain. Reset or loss of ADC PLL
lock asynchronously asserts the reused reset synchronizer; release takes two
SoC edges. The CPU clock/reset is independent of ADC lock. See [joystick.md](joystick.md).

## Joystick SW

`JOYSTICK_SW_N` enters a preserved two-flop receiver in `frog_joystick_button`
on the SoC clock, followed by a 250000-cycle (10 ms) filter on both edges.
The SDC cuts only its path to `button_meta_Q1H`; meta-to-sync and all debounce
paths remain timed. Reset initializes the receiver high and pressed state low.
A held input must requalify after reset. It neither resets the SoC nor depends
on ADC lock. Ordinary debounce state uses shared macros; receiver flops use the
same documented direct CDC exception as UART/PS2.
