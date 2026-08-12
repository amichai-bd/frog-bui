# DE10-Lite Pin Contract

## TLDR

`frog_cpu_de10_lite.qsf` is the pin-assignment source of truth for the Terasic
DE10-Lite/MAX 10 `10M50DAF484C7G`. All used IO is 3.3 V LVTTL except the
active-low keys, which use Schmitt-trigger inputs.

## Onboard IO

| Signal | Package pin(s) |
| --- | --- |
| `MAX10_CLK1_50` | `P11` |
| `KEY[0]`, `KEY[1]` | `B8`, `A7` |
| `SW[9:0]` | `F15, B14, A14, A13, B12, A12, C12, D12, C11, C10` (bit 9 to bit 0) |
| `LEDR[9:0]` | `B11, A11, D14, E14, C13, D13, B10, A10, A9, A8` (bit 9 to bit 0) |
| `VGA_R[3:0]` | `Y1, Y2, V1, AA1` |
| `VGA_G[3:0]` | `R1, R2, T2, W1` |
| `VGA_B[3:0]` | `N2, P4, T1, P1` |
| `VGA_HS`, `VGA_VS` | `N3`, `N1` |

The six eight-bit `HEX` assignments are listed explicitly in the QSF to keep
segment-to-pin review mechanical. HEX outputs are electrically active-low;
the wrapper passes the existing MMIO segment encoding through unchanged.

## GPIO Header IO

The DE10-Lite has no dedicated PS/2 connector and the FROG serial transport is
exposed on GPIO. The checked-in wiring contract is:

| FROG signal | GPIO index | Package pin | Electrical note |
| --- | ---: | --- | --- |
| `PS2_CLK` | 0 | `V10` | 3.3 V input with weak pull-up; external PS/2 level/power wiring must be safe. |
| `PS2_DAT` | 1 | `W10` | 3.3 V input with weak pull-up; receive-only. |
| `UART_RXD` | 3 | `W9` | 3.3 V input with weak pull-up; connect to adapter TX. |
| `UART_TXD` | 5 | `W8` | 3.3 V output; connect to adapter RX. |

External adapters must share board ground and must not drive 5 V into FPGA IO.
The pin locations follow the DE10-Lite board template; FROG-specific allocation
of those GPIO positions is owned by this spec and QSF.

## Reference Evidence

The onboard and header package locations were cross-checked on 2026-08-11
against the Terasic DE10-Lite System CD 2.2.0/System Builder board template and
the Intel MAX 10 DE10-Lite baseline pinout design (Quartus 16.1 baseline,
published 2017-06-12). Those sources define physical board connectivity;
`frog_cpu_de10_lite.qsf` defines which of those pins FROG actively uses.

## Safety And Review

- QSF package pins must be unique among top-level ports.
- Unused pins remain input tri-stated.
- Do not infer connector voltage compatibility from a logical port name.
- Any pin change updates this page and the QSF together and requires board-level
  review before programming.
