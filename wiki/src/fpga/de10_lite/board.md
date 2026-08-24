# DE10-Lite Board Contract

`frog_cpu_de10_lite_top` is the checked-in board boundary for the MAX 10
`10M50DAF484C7G`. It runs the CPU/platform and UART/debug logic from the 50 MHz
board oscillator, supplies a 25 MHz VGA domain, and binds typed platform records
to physical DE10-Lite IO.

## Checked-In Inputs

| Path | Job |
| --- | --- |
| `frog_cpu_de10_lite_top.sv` | CPU, memory/platform, UART/debug, clock/reset, and board-pin integration. |
| `frog_de10_25mhz_pll.sv` | Stable 50-to-25 MHz clock/lock wrapper interface. |
| `frog_clock_divider.sv` | Portable divide-by-two implementation used until builder materialization can substitute vendor IP. |
| `rv_button_reset_sync.sv` | Asynchronous assertion and two-flop synchronous reset release. |
| `frog_cpu_de10_lite.qpf/.qsf/.sdc` | Quartus revision, device/source/pin assignments, and clock constraints. |
| `frog_quartus_imem.sv`, `frog_quartus_dmem.sv`, `frog_quartus_vga_ram.sv` | MAX 10 block-RAM realizations selected only by the board QSF; portable simulation retains vendor-neutral arrays. |
| `build.yaml` | Builder-facing project, clock/reset, software-image, and generated-output contract. |

## Top-Level IO Behavior

| Port | Direction | Behavior |
| --- | --- | --- |
| `MAX10_CLK1_50` | input | 50 MHz reference and CPU/UART clock. |
| `SW[9:0]` | input | Read unchanged through `t_fpga_inputs.sw`. |
| `KEY[1:0]` | input | Board buttons are active-low; software sees active-high pressed bits. `KEY[0]` also asserts system reset. `KEY[1]` is application input only. |
| `LEDR[9:0]` | output | `t_fpga_outputs.ledr`. |
| `HEX0`-`HEX5` | output | Eight active-low segment bits from the six `t_fpga_outputs.hex*` fields. |
| `UART_RXD/TXD` | input/output | 115200 8-N-1 selected transport at 434 clocks/bit: packet debug when SW9=0, raw CPU application terminal when SW9=1. |
| `PS2_CLK/PS2_DAT` | input | Receive-only PS/2 clock/data, synchronized inside `ps2_keyboard`. |
| `VGA_R/G/B[3:0]`, `VGA_HS/VS` | output | Direct binding of `t_vga_outputs`; sync remains active-low and blanking remains owned by VGA RTL. |

## Integration Boundaries

The top instantiates `rv_cpu`, `rv_memory_subsystem`, `uart_ctrl`, and
`rv_uart_debug_ctrl`. UART/debug memory operations halt the CPU before using
the memory subsystem debug port. The wrapper does not recreate memory decode,
VGA timing, PS/2 decode, UART packets, or MMIO behavior.

SW9 is synchronized into the 50 MHz domain. It selects one complete UART
endpoint and resets the other: zero preserves all existing debug commands and
`load-image`; one connects raw bytes to `uart_terminal` and its CPU MMIO path.
Change SW9 only while the serial line is idle. A mode change abandons partial
bytes/packets by design, and terminal mode cannot issue a debug halt or memory
request.

Physical acceptance for `fpga-demo` first uses `SW9=0` to run packet `ping`,
halt/read/write/resume smoke, and `load-image`. After the CPU is resumed, move
`SW9` to one while idle and use the raw terminal. Type `yes`, send `5` and
require `Wrong, try again.`, then send `4` and require `Correct! LED party!`.
Observe the ten-LED chase, answer the next question with multi-digit `56`, and
type `q` to return to the menu. Observe
the VGA mode line change from `SW9=0: UART DEBUG` to
`SW9=1: UART TERMINAL`. LEDR0 remains the waiting marker and LEDR8 toggles as
the CPU-running heartbeat while waiting. The transcript proves physical RX/TX; the
heartbeat plus the terminal-mode reset/isolation of `rv_uart_debug_ctrl` prove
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
