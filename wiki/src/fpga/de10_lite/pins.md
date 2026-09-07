# DE10-Lite Pin Contract

`frog_cpu_de10_lite.qsf` is the pin-assignment source of truth for the Terasic
DE10-Lite/MAX 10 `10M50DAF484C7G`. All used IO is 3.3 V LVTTL except the
active-low keys, which use Schmitt-trigger inputs.

## Physical Keyboard Setup

For physical keyboard wiring, see [PS/2 Keyboard Setup](../../../presentations/frog-ps2-keyboard-setup.html).
The [Terasic manual](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/73/DE10_2D00_Lite_5F00_User_5F00_Manual.pdf#page=31)
maps JP1 physical pin 1 to GPIO[0]/V10 (FROG Clock), pin 2 to GPIO[1]/W10
(FROG Data), pin 29 to 3.3 V, and pin 30 to GND. Header numbers are not GPIO indices.
The main guide uses only two 4.7k signal pull-ups and a 3.3 V keyboard supply;
keyboard operation at 3.3 V is compatibility-dependent, not guaranteed.
The resistors do not convert 5 V levels. Power off before rewiring;
do not infer connector functions from wire colors. Documentation checks do not
constitute physical keyboard acceptance testing.

### Raw PS/2 Clock Bring-Up Diagnostic

The normal `basic-computer` image exposes a maintained, non-protocol-changing
diagnostic through `PS2_STATUS`; no LED is repurposed. Bit 11 (mask `0x00000800`)
latches when the FPGA observes any synchronized falling edge on `PS2_CLK`.
The bit can latch while receive is disabled and proves only clock activity at
GPIO[0]/V10. It does not prove valid `PS2_DAT` timing or a complete PS/2 frame.
`PS2_STATUS` bit 0 separately reports a complete FIFO entry.

With the existing 3.3 V wiring left unchanged, build and program from the issue
worktree, then use the UART control link:

```text
python tools/build/frog_builder.py -quartus_full_compile -selector basic-computer -software_toolchain wsl
python tools/build/frog_builder.py -safe_program -selector basic-computer
python tools/uart_ctrl/uart_ctrl.py --port COM5 --baud 1000000 --transport auto ping
python tools/uart_ctrl/uart_ctrl.py --port COM5 --baud 1000000 --transport auto halt
python tools/uart_ctrl/uart_ctrl.py --port COM5 --baud 1000000 --transport auto write 0x20000054 0x00000007
python tools/uart_ctrl/uart_ctrl.py --port COM5 --baud 1000000 --transport auto read 0x20000050
```

The last read should normally be `data=0x00000002`: FIFO empty, no activity.
If bit 11 immediately returns set, clear once more; repeated immediate activity
is itself evidence of clock edges or noise and should be investigated before
the key-press comparison. Press and release one physical keyboard key, such as
H, once. Do not type through the laptop/UART injection path. Read status again:

```text
python tools/uart_ctrl/uart_ctrl.py --port COM5 --baud 1000000 --transport auto read 0x20000050
```

Interpret the hexadecimal result with these masks:

- `(status & 0x00000800) == 0`: no synchronized falling edge reached the FPGA.
  Next observe CLOCK at breadboard row 8 and GPIO[0]/V10 with an oscilloscope or
  logic analyzer. Do not infer that DATA or the decoder is at fault, and do not
  change to 5 V or add a level shifter without a separate electrical decision.
- `(status & 0x00000800) != 0` and `(status & 0x1) == 0`: raw clock activity
  reached the FPGA but no complete event entered the FIFO. Next capture both
  CLOCK and DATA and check the 11-bit frame timing; bits `[10:7]` (`0x00000780`)
  show any sticky overflow/parity/frame/aggregate error already recognized.
- `(status & 0x00000800) != 0` and `(status & 0x1) != 0`: a clock edge and at
  least one complete frame were observed. Read the oldest event with
  `read 0x2000004c`; the next step is software scan-code translation or polling,
  not the physical clock path.

Write `0x00000007` to `0x20000054` again to clear FIFO and diagnostics while
keeping receive enabled, confirm status returns to `0x00000002`, and repeat.
Use the UART `resume` command after the diagnostic session if CPU execution
should continue. Quartus compilation and simulation do not count as physical
hardware acceptance; record the status observed on the programmed board.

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

## Expansion Header IO

The DE10-Lite has no dedicated PS/2 connector and the FROG serial transport is
exposed on the Arduino Uno R3 digital header. PS/2 remains on the separate
40-pin GPIO header. The checked-in wiring contract is:

| FROG signal | Board header position | Package pin | Electrical note |
| --- | --- | --- | --- |
| `PS2_CLK` | GPIO[0] | `V10` | 3.3 V input with weak pull-up; external PS/2 level/power wiring must be safe. |
| `PS2_DAT` | GPIO[1] | `W10` | 3.3 V input with weak pull-up; receive-only. |
| `UART_RXD` | Arduino D0/RX | `AB5` | 3.3 V input with weak pull-up; connect to adapter TX. |
| `UART_TXD` | Arduino D1/TX | `AB6` | 3.3 V output; connect to adapter RX. |
| `JOYSTICK_SW_N` | Arduino D2 (digital socket 2) | `AB7` | Active-low input; external 10k pull-up to 3.3 V plus explicit FPGA weak pull-up. |

External adapters must share board ground and must not drive 5 V into FPGA IO.
USB-UART wiring is crossed by signal role: adapter TX connects to Arduino D0/RX
and adapter RX connects to Arduino D1/TX. The pin locations follow the DE10-Lite
board template; FROG-specific allocation of those header positions is owned by
this spec and QSF.

The same pins carry the one packet protocol for debug/control, `load-image`,
and application input. SW9 has no UART function; no second cable, mode, or pin
map is involved.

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

## Analog Inputs

Joystick VRx uses Arduino A0/ADC_IN0 (ADC1 channel 1); VRy uses A1/ADC_IN1
(ADC1 channel 2). These are dedicated analog routes selected by the ADC core,
not new digital top-level ports. Retain 3.3 V joystick power and common ground;
SW uses previously unused digital D2/AB7 with the external 10k pull-up described
in the joystick guide; it is separate from the board slide-switch bus `SW[9:0]`.
The board front end scales a 5 V input range, so see
[the joystick guide](joystick.md) for expected raw counts and calibration.
