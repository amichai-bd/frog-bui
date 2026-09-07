# DE10-Lite Board Contract

`frog_cpu_de10_lite_top` is the checked-in board boundary for the MAX 10
`10M50DAF484C7G`. It derives one 25 MHz SoC clock from the 50 MHz board
oscillator for CPU/platform, UART host/control, PS/2, and VGA logic, and binds typed
platform records to physical DE10-Lite IO.

## Checked-In Inputs

| Path | Job |
| --- | --- |
| `frog_cpu_de10_lite_top.sv` | CPU, memory/platform, UART host/control, clock/reset, and board-pin integration. |
| `frog_de10_25mhz_pll.sv` | Stable 50-to-25 MHz clock/lock wrapper interface. |
| `frog_clock_divider.sv` | Portable divide-by-two implementation used until builder materialization can substitute vendor IP. |
| `rv_button_reset_sync.sv` | Asynchronous assertion and two-flop synchronous reset release. |
| `frog_cpu_de10_lite.qpf/.qsf/.sdc` | Quartus revision, device/source/pin assignments, and clock constraints. |
| `frog_quartus_imem.sv`, `frog_quartus_dmem.sv`, `frog_quartus_vga_ram.sv` | MAX 10 block-RAM realizations selected only by the board QSF; portable simulation retains vendor-neutral arrays. |
| `build.yaml` | Builder-facing project, clock/reset, software-image, and generated-output contract. |

## Top-Level IO Behavior

| Port | Direction | Behavior |
| --- | --- | --- |
| `MAX10_CLK1_50` | input | 50 MHz reference for the divide-by-two 25 MHz SoC clock. |
| `SW[9:0]` | input | Read unchanged through `t_fpga_inputs.sw`. |
| `KEY[1:0]` | input | Board buttons are active-low; software sees active-high pressed bits. `KEY[0]` also asserts system reset. `KEY[1]` is application input only. |
| `LEDR[9:0]` | output | `t_fpga_outputs.ledr`. |
| `HEX0`-`HEX5` | output | Eight active-low segment bits from the six `t_fpga_outputs.hex*` fields. |
| `UART_RXD/TXD` | input/output | 1000000 8-N-1 unified packet transport at 25 clocks/bit for host/control and application input. |
| `PS2_CLK/PS2_DAT` | input | Receive-only PS/2 clock/data, synchronized inside `ps2_keyboard`; `PS2_STATUS[11]` latches synchronized clock falling-edge activity without changing normal LED semantics. |
| `JOYSTICK_SW_N` | input | Arduino D2/AB7; active-low external switch, synchronized and debounced into `t_fpga_inputs.joystick_pressed`. |
| `VGA_R/G/B[3:0]`, `VGA_HS/VS` | output | Direct binding of `t_vga_outputs`; sync remains active-low and blanking remains owned by VGA RTL. |

## Integration Boundaries

The top instantiates `rv_cpu`, `rv_memory_subsystem`, `uart_ctrl`, and
`rv_uart_host_ctrl`. UART host peek/poke operations use the live memory-system
host port without changing CPU halt state. The wrapper does not recreate memory decode,
VGA timing, PS/2 decode, UART packets, or MMIO behavior.

One `uart_ctrl` endpoint owns the physical pair continuously. Host/control
commands route to `rv_uart_host_ctrl`; application-input routes atomically to
`uart_application_input` and CPU MMIO. SW9 remains an ordinary CPU-visible
switch and cannot reset, select, or isolate UART logic.

Physical acceptance for `fpga-demo` runs packet `ping`,
halt/read/write/resume smoke, and `load-image`, then sends packetized
application input while the CPU is resumed. Send `yes`, then `5` and require
`WRONG, TRY AGAIN.`, then `4` and require `CORRECT! LED PARTY!`.
Observe the ten-LED chase, answer the next question with multi-digit `56`, and
type `q` to return to the menu. Observe
the VGA status line remain `PACKET UART READY`. LEDR0 remains the waiting marker and LEDR8 toggles as
the CPU-running heartbeat while waiting. The transcript proves physical RX/TX; the
heartbeat plus successful application input prove the CPU remains running and
the application exchange contains no debug halt or host memory transaction.

`frog-welcome` is the default board image. It boots without a host, shows the
FROG welcome/status screen, selects eight modes with `SW[2:0]`, advances its
word table on a released-then-pressed `KEY1`, and drives LEDR plus all six HEX
outputs in sync with VGA. `fpga-demo` remains a separate selectable CPU-UART
question-and-answer image. For either selector, IMEM, DMEM, VGA text, and VGA
font artifacts must all come from one `frog.generated_software_image.v1`
manifest. Issue #32 validates and stages those four MIF inputs into the
materialized synthesis/full-compile project and records their hashes; #33 owns
memory-node binding/reload compatibility, and the builder's
[`safe_program`](programming.md) action owns authenticated programming.

## Generated Artifacts

QPF/QSF/SDC, RTL, and `build.yaml` are source. Quartus databases,
`output_files/`, generated projects, reports, MIF/SOF/POF files, and local
programmer state are ignored output under the builder-owned `workdir/fpga/`
flow.

## Analog Joystick

Arduino A0/A1 feed ADC1 channels 1/2 through `frog_de10_joystick` and the
existing typed platform inputs. See [joystick integration and acceptance](joystick.md).
The checked-in Qsys description is source; generated HDL/QIP is builder output.

`frog_joystick_button.sv` is an independent digital source in the QSF; it adds
SW conditioning without changing the ADC source, clock, or sampler.
