# RTL Module Interface Map

Purpose: give `frog-bui` exact mature FROG module boundaries while still leaving behavior and implementation to the ordered issues.

Rules for using this file:

- Treat each declaration as an interface contract and review aid, not as permission to bypass specs/tests.
- Define behavior, state, reset, assertions, and validation in HAS/MAS/BKM/spec files before or alongside implementation.
- Keep `rv_pkg.sv` as the single source of truth for shared structs/enums/constants used by these interfaces.
- Use `_i`/`_o` ports, `_d`/`_q` state, and pipeline suffixes such as `_Q101H` through `_Q104H` once the pipeline exists.

## Interface Index

| Group | Module | Mature reference path |
| --- | --- | --- |
| Other / Optional Smoke Blocks | `frog_counter` | `src/rtl/counter/frog_counter.sv` |
| PS2 Input | `ps2_keyboard` | `src/rtl/ps2_keyboard/ps2_keyboard.sv` |
| PS2 Input | `ps2_keyboard_rx` | `src/rtl/ps2_keyboard/ps2_keyboard_rx.sv` |
| CPU Core And Memory Subsystem | `rv_cpu` | `src/rtl/rv_cpu/rv_cpu.sv` |
| CPU Core And Memory Subsystem | `rv_csr` | `src/rtl/rv_cpu/rv_csr.sv` |
| CPU Core And Memory Subsystem | `rv_ctrl` | `src/rtl/rv_cpu/rv_ctrl.sv` |
| CPU Core And Memory Subsystem | `rv_ctrl_decode` | `src/rtl/rv_cpu/rv_ctrl_decode.sv` |
| CPU Core And Memory Subsystem | `rv_dec` | `src/rtl/rv_cpu/rv_dec.sv` |
| CPU Core And Memory Subsystem | `rv_dmem_ram` | `src/rtl/rv_cpu/rv_dmem_ram.sv` |
| CPU Core And Memory Subsystem | `rv_dmem_wrap` | `src/rtl/rv_cpu/rv_dmem_wrap.sv` |
| CPU Core And Memory Subsystem | `rv_exe` | `src/rtl/rv_cpu/rv_exe.sv` |
| CPU Core And Memory Subsystem | `rv_if` | `src/rtl/rv_cpu/rv_if.sv` |
| CPU Core And Memory Subsystem | `rv_imem` | `src/rtl/rv_cpu/rv_imem.sv` |
| CPU Core And Memory Subsystem | `rv_ls` | `src/rtl/rv_cpu/rv_ls.sv` |
| CPU Core And Memory Subsystem | `rv_ma` | `src/rtl/rv_cpu/rv_ma.sv` |
| CPU Core And Memory Subsystem | `rv_memory_subsystem` | `src/rtl/rv_cpu/rv_memory_subsystem.sv` |
| CPU Core And Memory Subsystem | `rv_mmio` | `src/rtl/rv_cpu/rv_mmio.sv` |
| CPU Core And Memory Subsystem | `rv_uart_debug_ctrl` | `src/rtl/rv_cpu/rv_uart_debug_ctrl.sv` |
| VGA Subsystem | `rv_graphics_engine` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_graphics_engine.sv` |
| VGA Subsystem | `rv_vga_font_mem_wrap` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_mem_wrap.sv` |
| VGA Subsystem | `rv_vga_font_ram` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_ram.sv` |
| VGA Subsystem | `rv_vga_subsystem` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_subsystem.sv` |
| VGA Subsystem | `rv_vga_sync_gen` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_sync_gen.sv` |
| VGA Subsystem | `rv_vga_text_mem_wrap` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_mem_wrap.sv` |
| VGA Subsystem | `rv_vga_text_ram` | `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_ram.sv` |
| CPU Core And Memory Subsystem | `rv_wb` | `src/rtl/rv_cpu/rv_wb.sv` |
| UART Debug Controller | `uart_ctrl` | `src/rtl/uart_ctrl/uart_ctrl.sv` |
| UART Debug Controller | `uart_ctrl_cr_mmio` | `src/rtl/uart_ctrl/uart_ctrl_cr_mmio.sv` |
| UART Debug Controller | `uart_ctrl_packet_rx` | `src/rtl/uart_ctrl/uart_ctrl_packet_rx.sv` |
| UART Debug Controller | `uart_ctrl_packet_tx` | `src/rtl/uart_ctrl/uart_ctrl_packet_tx.sv` |
| UART Debug Controller | `uart_ctrl_rx` | `src/rtl/uart_ctrl/uart_ctrl_rx.sv` |
| UART Debug Controller | `uart_ctrl_standalone` | `src/rtl/uart_ctrl/uart_ctrl_standalone.sv` |
| UART Debug Controller | `uart_ctrl_tx` | `src/rtl/uart_ctrl/uart_ctrl_tx.sv` |
| DE10-Lite FPGA Wrapper | `frog_clock_divider` | `src/fpga/rv_cpu/de10_lite/frog_clock_divider.sv` |
| DE10-Lite FPGA Wrapper | `frog_cpu_de10_lite_top` | `src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite_top.sv` |
| DE10-Lite FPGA Wrapper | `frog_de10_25mhz_pll` | `src/fpga/rv_cpu/de10_lite/frog_de10_25mhz_pll.sv` |
| DE10-Lite FPGA Wrapper | `rv_button_reset_sync` | `src/fpga/rv_cpu/de10_lite/rv_button_reset_sync.sv` |

## Declarations

### Other / Optional Smoke Blocks

#### `frog_counter`

Mature reference path: `src/rtl/counter/frog_counter.sv`

```systemverilog
module frog_counter #(
    parameter int COUNTER_WIDTH = 32
) (
    input  logic        clk,
    input  logic        clk_25MHz,
    input  logic        rst,

    input  logic [9:0]  SW,
    output logic [3:0]  VGA_B,
    output logic [3:0]  VGA_G,
    output logic        VGA_HS,
    output logic [3:0]  VGA_R,
    output logic        VGA_VS,
    output logic [7:0]  HEX0,
    output logic [7:0]  HEX1,
    output logic [7:0]  HEX2,
    output logic [7:0]  HEX3,
    output logic [7:0]  HEX4,
    output logic [7:0]  HEX5,
    input  logic [1:0]  KEY,
    output logic [9:0]  LEDR
);
```

### PS2 Input

#### `ps2_keyboard`

Mature reference path: `src/rtl/ps2_keyboard/ps2_keyboard.sv`

```systemverilog
module ps2_keyboard #(
    parameter int FIFO_DEPTH = 8,
    parameter int FIFO_COUNT_WIDTH = 4
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       ps2_clk,
    input  logic       ps2_data,
    input  logic       enable,
    input  logic       clear_fifo,
    input  logic       clear_errors,
    input  logic       pop,
    output logic [9:0] rd_entry,
    output logic       rd_valid,
    output logic       fifo_empty,
    output logic       fifo_full,
    output logic [FIFO_COUNT_WIDTH-1:0] fifo_count,
    output logic       overflow_seen,
    output logic       parity_error_seen,
    output logic       frame_error_seen,
    output logic       error_seen,
    output logic       scan_code_valid_debug,
    output logic [7:0] scan_code_debug
);
```

#### `ps2_keyboard_rx`

Mature reference path: `src/rtl/ps2_keyboard/ps2_keyboard_rx.sv`

```systemverilog
module ps2_keyboard_rx (
    input  logic       clk,
    input  logic       rst,
    input  logic       ps2_clk,
    input  logic       ps2_data,
    output logic [7:0] scan_code,
    output logic       scan_code_valid,
    output logic       parity_error,
    output logic       frame_error,
    output logic [3:0] debug_bit_count
);
```

### CPU Core And Memory Subsystem

#### `rv_cpu`

Mature reference path: `src/rtl/rv_cpu/rv_cpu.sv`

```systemverilog
module rv_cpu
    import rv_pkg::*;
(
    input  logic        clk,
    input  logic        rst,

    input  logic        debug_halt_req,
    input  logic        debug_pc_rst,
    output logic        debug_halt_ack,

    input  logic [31:0] imem_instruction_Q101H,
    input  logic [31:0] dmem_rd_data_Q104H,

    output logic [31:0] imem_word_addr_Q100H,
    output logic        imem_rd_en_Q100H,
    output t_core2mem_req core2dmem_req_Q103H,
    output logic        core2dmem_req_valid_Q103H,
    output t_retire     retire_Q104H,
    output logic        retire_valid_Q104H
);
```

#### `rv_csr`

Mature reference path: `src/rtl/rv_cpu/rv_csr.sv`

```systemverilog
module rv_csr
    import rv_pkg::*;
(
    input  logic      clk,
    input  logic      rst,
    input  t_csr_req  csr_req_Q102H,
    input  logic      csr_req_valid_Q102H,
    input  t_csr_trap_req csr_trap_req_Q102H,
    input  t_retire   retire_Q104H,
    input  logic      retire_valid_Q104H,

    output t_csr_resp csr_resp_Q102H
);
```

#### `rv_ctrl`

Mature reference path: `src/rtl/rv_cpu/rv_ctrl.sv`

```systemverilog
module rv_ctrl
    import rv_pkg::*;
(
    input  logic         clk,
    input  logic         rst,
    input  logic         debug_halt_req,
    input  logic [31:0]  instruction_Q101H,
    input  logic         instruction_valid_Q101H,
    input  logic         branch_cond_met_Q102H,
    input  logic         csr_redirect_Q102H,
    input  logic         csr_illegal_Q102H,
    input  logic         branch_target_already_fetching_Q102H,
    output logic         debug_halt_ack,
    output t_if_ctrl     if_ctrl,
    output t_decode_ctrl decode_ctrl,
    output t_exe_ctrl    exe_ctrl,
    output logic         exe_ctrl_valid_Q102H,
    output t_ma_ctrl     ma_ctrl,
    output t_wb_ctrl     wb_ctrl,
    output logic         wb_ctrl_valid_Q104H
);
```

#### `rv_ctrl_decode`

Mature reference path: `src/rtl/rv_cpu/rv_ctrl_decode.sv`

```systemverilog
module rv_ctrl_decode
    import rv_pkg::*;
(
    input  logic        instruction_valid_Q101H,
    input  logic [31:0] instruction_Q101H,

    output t_ctrl       ctrl_Q101H,
    output logic        ctrl_valid_Q101H
);
```

#### `rv_dec`

Mature reference path: `src/rtl/rv_cpu/rv_dec.sv`

```systemverilog
module rv_dec
    import rv_pkg::*;
(
    input  logic         clk,
    input  logic         rst,
    input  t_decode_ctrl ctrl,
    input  logic [31:0]  pc_Q101H,
    input  logic [31:0]  instruction_Q101H,
    input  t_wb2rf_req   wb2rf_req_Q104H,

    output logic [31:0]  pc_Q102H,
    output logic [31:0]  instruction_Q102H,
    output logic [31:0]  reg_data1_Q102H,
    output logic [31:0]  reg_data2_Q102H,
    output logic [31:0]  imm_Q102H
);
```

#### `rv_dmem_ram`

Mature reference path: `src/rtl/rv_cpu/rv_dmem_ram.sv`

```systemverilog
module rv_dmem_ram
    import rv_pkg::*;
#(
    parameter int DMEM_SIZE_WORDS = 16 * 1024,
    parameter DMEM_INIT_FILE = ""
) (
    input  logic        clk,
    input  logic [31:0] word_addr,
    input  logic        wr_en,
    input  logic        rd_en,
    input  logic [31:0] wr_data,
    input  logic [3:0]  byte_en,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,
    output logic [31:0] rd_data
);
```

#### `rv_dmem_wrap`

Mature reference path: `src/rtl/rv_cpu/rv_dmem_wrap.sv`

```systemverilog
module rv_dmem_wrap
    import rv_pkg::*;
#(
    parameter int MEM_SIZE_BYTES = 64 * 1024,
    parameter int MEM_SIZE_WORDS = MEM_SIZE_BYTES / 4,
    parameter logic [31:0] BASE_ADDR = 32'h0000_0000,
    parameter DMEM_INIT_FILE = ""
) (
    input  logic        clk,

    input  logic [31:0] addr_Q103H,
    input  logic [31:0] wr_data_Q103H,
    input  logic        wr_en_Q103H,
    input  logic        rd_en_Q103H,
    input  logic        is_signed_Q103H,
    input  logic [3:0]  byte_en_Q103H,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,

    output logic [31:0] rd_data_Q104H
);
```

#### `rv_exe`

Mature reference path: `src/rtl/rv_cpu/rv_exe.sv`

```systemverilog
module rv_exe
    import rv_pkg::*;
(
    input  logic        clk,
    input  logic        rst,
    input  t_exe_ctrl   ctrl,
    input  logic [31:0] pc_Q102H,
    input  logic [31:0] reg_data1_Q102H,
    input  logic [31:0] reg_data2_Q102H,
    input  logic [31:0] imm_Q102H,
    input  logic [31:0] instruction_Q102H,
    input  logic [31:0] wb_data_Q103H,
    input  logic [31:0] wb_data_Q104H,
    input  t_csr_resp    csr_resp_Q102H,

    output logic        branch_cond_met_Q102H,
    output logic [31:0] branch_target_Q102H,
    output logic [31:0] pc_Q103H,
    output logic [31:0] instruction_Q103H,
    output logic [31:0] pc_plus4_Q103H,
    output logic [31:0] alu_out_Q103H,
    output logic [31:0] csr_wr_data_Q102H,
    output logic [31:0] csr_rd_data_Q103H,
    output logic [31:0] dmem_wr_data_Q103H
);
```

#### `rv_if`

Mature reference path: `src/rtl/rv_cpu/rv_if.sv`

```systemverilog
module rv_if
    import rv_pkg::*;
(
    input  logic      clk,
    input  logic      rst,
    input  logic      debug_pc_rst,
    input  t_if_ctrl  ctrl,
    input  logic [31:0] branch_target_Q102H,
    input  logic [31:0] imem_instruction_Q101H,

    output logic [31:0] imem_word_addr_Q100H,
    output logic        imem_rd_en_Q100H,
    output logic [31:0] instruction_Q101H,
    output logic [31:0] pc_Q101H,
    output logic        instruction_valid_Q101H,
    output logic        branch_target_already_fetching_Q102H
);
```

#### `rv_imem`

Mature reference path: `src/rtl/rv_cpu/rv_imem.sv`

```systemverilog
module rv_imem
    import rv_pkg::*;
#(
    parameter int IMEM_SIZE_WORDS = 16 * 1024,
    parameter IMEM_INIT_FILE = ""
) (
    input  logic        clk,
    input  logic [31:0] word_addr,
    input  logic        rd_en,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,
    output logic [31:0] instruction
);
```

#### `rv_ls`

Mature reference path: `src/rtl/rv_cpu/rv_ls.sv`

```systemverilog
module rv_ls
    import rv_pkg::*;
#(
    parameter int DMEM_SIZE_BYTES = 64 * 1024,
    parameter int VGA_TEXT_SIZE_BYTES = 4 * 1024,
    parameter int VGA_FONT_SIZE_BYTES = 4 * 1024,
    parameter logic [31:0] DMEM_BASE_ADDR = 32'h0000_0000,
    parameter logic [31:0] MMIO_BASE_ADDR = 32'h2000_0000,
    parameter logic [31:0] VGA_TEXT_BASE_ADDR = 32'h3000_0000,
    parameter logic [31:0] VGA_FONT_BASE_ADDR = 32'h3000_1000,
    parameter int MMIO_SIZE_BYTES = 4 * 1024,
    parameter DMEM_INIT_FILE = "",
    parameter VGA_TEXT_INIT_FILE = "",
    parameter VGA_FONT_INIT_FILE = ""
) (
    input  logic        clk,
    input  logic        clk_25MHz,
    input  logic        rst,
    input  logic        rst_25MHz,

    input  t_core2mem_req core2dmem_req_Q103H,
    input  logic          core2dmem_req_valid_Q103H,

    input  t_fpga_inputs  fpga_inputs,
    output t_fpga_outputs fpga_outputs,
    output t_vga_outputs  vga_outputs,

    output logic [31:0] dmem_rd_data_Q104H,

    input  t_debug_mem_req  debug_mem_req,
    input  logic            debug_mem_req_valid,
    output t_debug_mem_resp debug_mem_resp,
    output logic            debug_mem_resp_valid
);
```

#### `rv_ma`

Mature reference path: `src/rtl/rv_cpu/rv_ma.sv`

```systemverilog
module rv_ma
    import rv_pkg::*;
(
    input  logic          clk,
    input  logic          rst,
    input  t_ma_ctrl      ctrl,
    input  logic [31:0]   pc_plus4_Q103H,
    input  logic [31:0]   alu_out_Q103H,
    input  logic [31:0]   csr_rd_data_Q103H,
    input  logic [31:0]   dmem_wr_data_Q103H,
    input  logic [31:0]   dmem_rd_data_Q104H,

    output t_core2mem_req core2dmem_req_Q103H,
    output logic          core2dmem_req_valid_Q103H,
    output logic [31:0]   wb_data_Q103H,
    output logic [31:0]   pre_wb_data_Q104H
);
```

#### `rv_memory_subsystem`

Mature reference path: `src/rtl/rv_cpu/rv_memory_subsystem.sv`

```systemverilog
module rv_memory_subsystem
    import rv_pkg::*;
#(
    parameter int IMEM_SIZE_WORDS = FROG_IMEM_SIZE_WORDS,
    parameter int DMEM_SIZE_BYTES = FROG_DMEM_SIZE_BYTES,
    parameter int VGA_TEXT_SIZE_BYTES = FROG_VGA_SIZE_BYTES,
    parameter int VGA_FONT_SIZE_BYTES = FROG_VGA_FONT_SIZE_BYTES,
    parameter logic [31:0] DMEM_BASE_ADDR = FROG_DMEM_BASE_ADDR,
    parameter logic [31:0] MMIO_BASE_ADDR = FROG_MMIO_BASE_ADDR,
    parameter logic [31:0] VGA_TEXT_BASE_ADDR = FROG_VGA_BASE_ADDR,
    parameter logic [31:0] VGA_FONT_BASE_ADDR = FROG_VGA_FONT_BASE_ADDR,
    parameter int MMIO_SIZE_BYTES = FROG_MMIO_SIZE_BYTES,
    parameter IMEM_INIT_FILE = "",
    parameter DMEM_INIT_FILE = "",
    parameter VGA_TEXT_INIT_FILE = "",
    parameter VGA_FONT_INIT_FILE = ""
) (
    input  logic          clk,
    input  logic          clk_25MHz,
    input  logic          rst,
    input  logic          rst_25MHz,

    input  logic [31:0]   imem_word_addr_Q100H,
    input  logic          imem_rd_en_Q100H,
    output logic [31:0]   instruction_Q101H,

    input  t_debug_mem_req  debug_mem_req,
    input  logic            debug_mem_req_valid,
    output t_debug_mem_resp debug_mem_resp,
    output logic            debug_mem_resp_valid,

    input  t_core2mem_req core2dmem_req_Q103H,
    input  logic          core2dmem_req_valid_Q103H,
    input  t_fpga_inputs  fpga_inputs,
    output t_fpga_outputs fpga_outputs,
    output t_vga_outputs  vga_outputs,
    output logic [31:0]   dmem_rd_data_Q104H
);
```

#### `rv_mmio`

Mature reference path: `src/rtl/rv_cpu/rv_mmio.sv`

```systemverilog
module rv_mmio
    import rv_pkg::*;
#(
    parameter logic [31:0] BASE_ADDR = FROG_MMIO_BASE_ADDR
) (
    input  logic        clk,
    input  logic        rst,

    input  t_core2mem_req core_req_Q103H,
    input  logic           core_req_valid_Q103H,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic           debug_resp_valid,

    input  t_fpga_inputs  fpga_inputs,

    output t_fpga_outputs fpga_outputs,
    output t_vga_color    vga_text_color,
    input  t_vga_status   vga_status,

    output logic [31:0] rd_data_Q104H
);
```

#### `rv_uart_debug_ctrl`

Mature reference path: `src/rtl/rv_cpu/rv_uart_debug_ctrl.sv`

```systemverilog
module rv_uart_debug_ctrl
    import rv_pkg::*;
(
    input  logic            clk,
    input  logic            rst,

    input  t_debug_mem_req  req,
    input  logic            req_valid,
    output t_debug_mem_resp resp,
    output logic            resp_valid,

    input  logic            debug_halt_ack,
    output logic            debug_halt_req,
    output logic            debug_pc_rst
);
```

### VGA Subsystem

#### `rv_graphics_engine`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_graphics_engine.sv`

```systemverilog
module rv_graphics_engine
    import rv_pkg::*;
#(
    parameter int TEXT_COLS = 80,
    parameter int TEXT_ROWS = 30,
    parameter int CHAR_W    = 8,
    parameter int CHAR_H    = 16
) (
    input  logic         clk_25MHz,
    input  logic         rst,
    input  t_vga_color   vga_text_color,

    output t_vga_outputs vga_outputs,
    output t_vga_status  vga_status,

    output logic [11:0]  vga_text_addr_V0H,
    input  logic [7:0]   vga_text_char_V1H,
    output logic [11:0]  vga_font_addr_V1H,
    input  logic [7:0]   vga_font_row_bits_V2H
);
```

#### `rv_vga_font_mem_wrap`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_mem_wrap.sv`

```systemverilog
module rv_vga_font_mem_wrap
    import rv_pkg::*;
#(
    parameter int MEM_SIZE_BYTES = 4 * 1024,
    parameter int MEM_SIZE_WORDS = MEM_SIZE_BYTES / 4,
    parameter logic [31:0] BASE_ADDR = 32'h3000_1000,
    parameter RAM_INIT_FILE = ""
) (
    input  logic        clk,
    input  logic        clk_25MHz,

    input  logic [31:0] cpu_addr_Q103H,
    input  logic [31:0] cpu_wr_data_Q103H,
    input  logic        cpu_wr_en_Q103H,
    input  logic        cpu_rd_en_Q103H,
    input  logic [3:0]  cpu_byte_en_Q103H,
    input  logic        cpu_is_signed_Q103H,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,

    output logic [31:0] cpu_rd_data_Q104H,

    input  logic [11:0] vga_font_addr_V1H,
    output logic [7:0]  vga_font_row_bits_V2H
);
```

#### `rv_vga_font_ram`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_font_ram.sv`

```systemverilog
module rv_vga_font_ram
    import rv_pkg::*;
#(
    parameter int MEM_SIZE_WORDS = 1024,
    parameter RAM_INIT_FILE = ""
) (
    input  logic        cpu_clk,
    input  logic [31:0] cpu_addr,
    input  logic        cpu_wr_en,
    input  logic        cpu_rd_en,
    input  logic [31:0] cpu_wr_data,
    input  logic [3:0]  cpu_byte_en,
    output logic [31:0] cpu_rd_data,

    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,

    input  logic        vga_clk,
    input  logic [31:0] vga_addr,
    output logic [31:0] vga_rd_data
);
```

#### `rv_vga_subsystem`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_subsystem.sv`

```systemverilog
module rv_vga_subsystem
    import rv_pkg::*;
#(
    parameter int TEXT_MEM_SIZE_BYTES = FROG_VGA_SIZE_BYTES,
    parameter logic [31:0] TEXT_BASE_ADDR = FROG_VGA_BASE_ADDR,
    parameter TEXT_RAM_INIT_FILE = "",
    parameter int FONT_MEM_SIZE_BYTES = FROG_VGA_FONT_SIZE_BYTES,
    parameter logic [31:0] FONT_BASE_ADDR = FROG_VGA_FONT_BASE_ADDR,
    parameter FONT_RAM_INIT_FILE = ""
) (
    input  logic         clk,
    input  logic         clk_25MHz,
    input  logic         rst,

    input  logic [31:0]  cpu_addr_Q103H,
    input  logic [31:0]  cpu_wr_data_Q103H,
    input  logic         cpu_text_wr_en_Q103H,
    input  logic         cpu_text_rd_en_Q103H,
    input  logic         cpu_font_wr_en_Q103H,
    input  logic         cpu_font_rd_en_Q103H,
    input  logic [3:0]   cpu_byte_en_Q103H,
    input  logic         cpu_is_signed_Q103H,
    input  t_debug_mem_req debug_text_req,
    input  logic           debug_text_req_valid,
    output t_debug_mem_resp debug_text_resp,
    output logic            debug_text_resp_valid,
    input  t_debug_mem_req debug_font_req,
    input  logic           debug_font_req_valid,
    output t_debug_mem_resp debug_font_resp,
    output logic            debug_font_resp_valid,
    input  t_vga_color   vga_text_color,
    output logic [31:0]  cpu_text_rd_data_Q104H,
    output logic [31:0]  cpu_font_rd_data_Q104H,

    output t_vga_outputs vga_outputs,
    output t_vga_status  vga_status
);
```

#### `rv_vga_sync_gen`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_sync_gen.sv`

```systemverilog
module rv_vga_sync_gen #(
    parameter int H_VISIBLE = 640,
    parameter int H_FRONT   = 16,
    parameter int H_SYNC    = 96,
    parameter int H_BACK    = 48,
    parameter int V_VISIBLE = 480,
    parameter int V_FRONT   = 10,
    parameter int V_SYNC    = 2,
    parameter int V_BACK    = 33
) (
    input  logic       clk_25MHz,
    input  logic       rst,

    output logic       vga_h_sync,
    output logic       vga_v_sync,
    output logic       in_display_area,
    output logic       hblank,
    output logic       vblank,
    output logic [9:0] counter_x,
    output logic [9:0] counter_y
);
```

#### `rv_vga_text_mem_wrap`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_mem_wrap.sv`

```systemverilog
module rv_vga_text_mem_wrap
    import rv_pkg::*;
#(
    parameter int MEM_SIZE_BYTES = 4 * 1024,
    parameter int MEM_SIZE_WORDS = MEM_SIZE_BYTES / 4,
    parameter logic [31:0] BASE_ADDR = 32'h3000_0000,
    parameter RAM_INIT_FILE = ""
) (
    input  logic        clk,
    input  logic        clk_25MHz,

    input  logic [31:0] cpu_addr_Q103H,
    input  logic [31:0] cpu_wr_data_Q103H,
    input  logic        cpu_wr_en_Q103H,
    input  logic        cpu_rd_en_Q103H,
    input  logic [3:0]  cpu_byte_en_Q103H,
    input  logic        cpu_is_signed_Q103H,
    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,

    output logic [31:0] cpu_rd_data_Q104H,

    input  logic [11:0] vga_char_addr_V0H,
    output logic [7:0]  vga_char_V1H
);
```

#### `rv_vga_text_ram`

Mature reference path: `src/rtl/rv_cpu/rv_vga_subsystem/rv_vga_text_ram.sv`

```systemverilog
module rv_vga_text_ram
    import rv_pkg::*;
#(
    parameter int MEM_SIZE_WORDS = 1024,
    parameter RAM_INIT_FILE = ""
) (
    input  logic        cpu_clk,
    input  logic [31:0] cpu_addr,
    input  logic        cpu_wr_en,
    input  logic        cpu_rd_en,
    input  logic [31:0] cpu_wr_data,
    input  logic [3:0]  cpu_byte_en,
    output logic [31:0] cpu_rd_data,

    input  t_debug_mem_req debug_req,
    input  logic           debug_req_valid,
    output t_debug_mem_resp debug_resp,
    output logic            debug_resp_valid,

    input  logic        vga_clk,
    input  logic [31:0] vga_addr,
    output logic [31:0] vga_rd_data
);
```

### CPU Core And Memory Subsystem

#### `rv_wb`

Mature reference path: `src/rtl/rv_cpu/rv_wb.sv`

```systemverilog
module rv_wb
    import rv_pkg::*;
(
    input  logic        clk,
    input  logic        rst,
    input  t_wb_ctrl    ctrl,
    input  logic        ctrl_valid_Q104H,
    input  logic        ready_Q103H,
    input  logic [31:0] pc_Q103H,
    input  logic [31:0] instruction_Q103H,
    input  logic [31:0] pre_wb_data_Q104H,
    input  logic [31:0] dmem_rd_data_Q104H,

    output t_wb2rf_req  wb2rf_req_Q104H,
    output t_retire     retire_Q104H,
    output logic        retire_valid_Q104H
);
```

### UART Debug Controller

#### `uart_ctrl`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl.sv`

```systemverilog
module uart_ctrl
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217,
    parameter logic [31:0] IMPLEMENTATION_ID = 32'h5543_5452
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        uart_rx,
    output logic        uart_tx,

    output t_uart_ctrl_mmio_req  mmio_req,
    output logic                 mmio_req_valid,
    input  t_uart_ctrl_mmio_resp mmio_resp,

    output logic [15:0] crc_error_count,
    output logic [15:0] frame_error_count
);
```

#### `uart_ctrl_cr_mmio`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_cr_mmio.sv`

```systemverilog
module uart_ctrl_cr_mmio
    import uart_ctrl_pkg::*;
(
    input  logic        clk,
    input  logic        rst,

    input  t_uart_ctrl_mmio_req req,
    input  logic                req_valid,

    input  logic [9:0]  switches,
    input  logic [15:0] crc_error_count,
    input  logic [15:0] frame_error_count,

    output t_uart_ctrl_mmio_resp resp,

    output logic [9:0]  LEDR,
    output logic [7:0]  HEX0,
    output logic [7:0]  HEX1,
    output logic [7:0]  HEX2,
    output logic [7:0]  HEX3,
    output logic [7:0]  HEX4,
    output logic [7:0]  HEX5
);
```

#### `uart_ctrl_packet_rx`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_packet_rx.sv`

```systemverilog
module uart_ctrl_packet_rx
    import uart_ctrl_pkg::*;
(
    input  logic           clk,
    input  logic           rst,
    input  logic           rx_valid,
    input  logic [7:0]     rx_data,
    input  logic           rx_frame_error,

    output logic           cmd_valid,
    output t_uart_ctrl_cmd cmd,
    output logic [15:0]    crc_error_count,
    output logic [15:0]    frame_error_count
);
```

#### `uart_ctrl_packet_tx`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_packet_tx.sv`

```systemverilog
module uart_ctrl_packet_tx
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        start,
    input  logic [7:0]  status,
    input  logic [7:0]  seq,
    input  logic [31:0] address,
    input  logic [31:0] data,
    input  logic [3:0]  byte_en,

    output logic        busy,
    output logic        uart_tx
);
```

#### `uart_ctrl_rx`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_rx.sv`

```systemverilog
module uart_ctrl_rx
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       uart_rx,

    output logic       rx_valid,
    output logic [7:0] rx_data,
    output logic       rx_frame_error
);
```

#### `uart_ctrl_standalone`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_standalone.sv`

```systemverilog
module uart_ctrl_standalone
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       uart_rx,
    output logic       uart_tx,

    input  logic [9:0] switches,
    output logic [9:0] LEDR,
    output logic [7:0] HEX0,
    output logic [7:0] HEX1,
    output logic [7:0] HEX2,
    output logic [7:0] HEX3,
    output logic [7:0] HEX4,
    output logic [7:0] HEX5
);
```

#### `uart_ctrl_tx`

Mature reference path: `src/rtl/uart_ctrl/uart_ctrl_tx.sv`

```systemverilog
module uart_ctrl_tx
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       tx_valid,
    input  logic [7:0] tx_data,

    output logic       tx_ready,
    output logic       uart_tx
);
```

### DE10-Lite FPGA Wrapper

#### `frog_clock_divider`

Mature reference path: `src/fpga/rv_cpu/de10_lite/frog_clock_divider.sv`

```systemverilog
module frog_clock_divider #(
    parameter int unsigned HALF_PERIOD_CYCLES = 12_500_000
) (
    input  logic clk,
    input  logic rst,
    output logic divided_clk
);
```

#### `frog_cpu_de10_lite_top`

Mature reference path: `src/fpga/rv_cpu/de10_lite/frog_cpu_de10_lite_top.sv`

```systemverilog
module frog_cpu_de10_lite_top
    import rv_pkg::*, uart_ctrl_pkg::*;
(
    input  logic        MAX10_CLK1_50,
    input  logic [9:0]  SW,
    input  logic [1:0]  KEY,
    input  logic        uart_rx,
    input  logic        PS2_CLK,
    input  logic        PS2_DATA,
    output logic        uart_tx,
    output logic [3:0]  VGA_B,
    output logic [3:0]  VGA_G,
    output logic        VGA_HS,
    output logic [3:0]  VGA_R,
    output logic        VGA_VS,
    output logic [7:0]  HEX0,
    output logic [7:0]  HEX1,
    output logic [7:0]  HEX2,
    output logic [7:0]  HEX3,
    output logic [7:0]  HEX4,
    output logic [7:0]  HEX5,
    output logic [9:0]  LEDR
);
```

#### `frog_de10_25mhz_pll`

Mature reference path: `src/fpga/rv_cpu/de10_lite/frog_de10_25mhz_pll.sv`

```systemverilog
module frog_de10_25mhz_pll (
    input  logic refclk_50mhz,
    output logic outclk_25mhz,
    output logic locked
);
```

#### `rv_button_reset_sync`

Mature reference path: `src/fpga/rv_cpu/de10_lite/rv_button_reset_sync.sv`

```systemverilog
module rv_button_reset_sync #(
    parameter int DEBOUNCE_CYCLES = 1024,
    parameter bit ACTIVE_LOW = 1'b1
) (
    input  logic clk,
    input  logic rst,
    input  logic button_async,
    output logic button_reset
);
```
