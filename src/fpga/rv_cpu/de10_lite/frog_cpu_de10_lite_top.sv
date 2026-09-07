// FROG RV32I SoC top for the Terasic DE10-Lite board.
// Binds board IO to the CPU/platform and runs the complete SoC from the
// lock-qualified 25 MHz clock derived from the 50 MHz board reference.

`include "../../../rtl/common/macros.svh"

module frog_cpu_de10_lite_top
#(
    parameter int UART_CLKS_PER_BIT = 25
) (
    input  logic       MAX10_CLK1_50,
    input  logic [9:0] SW,
    input  logic [1:0] KEY,

    input  logic       UART_RXD,
    output logic       UART_TXD,
    input  logic       PS2_CLK,
    input  logic       PS2_DAT,
    input  logic       JOYSTICK_SW_N,

    output logic [9:0] LEDR,
    output logic [7:0] HEX0,
    output logic [7:0] HEX1,
    output logic [7:0] HEX2,
    output logic [7:0] HEX3,
    output logic [7:0] HEX4,
    output logic [7:0] HEX5,

    output logic [3:0] VGA_R,
    output logic [3:0] VGA_G,
    output logic [3:0] VGA_B,
    output logic       VGA_HS,
    output logic       VGA_VS
);

    logic clk_25MHz;
    logic pixel_clock_locked;
    logic rst_ref;
    logic rst_soc;

    logic                 debug_halt_req;
    logic                 debug_pc_rst;
    logic                 debug_halt_ack;
    rv_pkg::t_host_mem_req       host_mem_req;
    logic                 host_mem_req_valid;
    logic                 host_mem_req_ready;
    rv_pkg::t_host_mem_resp      host_mem_resp;
    uart_ctrl_pkg::t_uart_ctrl_host_req uart_host_req;
    logic                 uart_host_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_host_resp uart_host_resp;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req uart_application_input_req;
    logic                 uart_application_input_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp uart_application_input_resp;
    uart_ctrl_pkg::t_uart_ctrl_mmio_req  uart_mmio_req;
    logic                 uart_mmio_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_mmio_resp uart_mmio_resp;
    logic [15:0]          uart_crc_error_count;
    logic [15:0]          uart_frame_error_count;
    logic                 packet_uart_tx;

    logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H;
    logic                 imem_rd_en_Q100H;
    rv_pkg::t_core2mem_req        core2dmem_req_Q103H;
    logic                 core2dmem_req_valid_Q103H;
    logic                 core2dmem_ready_Q103H;
    logic [rv_pkg::RV_XLEN-1:0]   dmem_rd_data_Q104H;
    rv_pkg::t_retire              retire_Q104H;
    logic                 retire_valid_Q104H;
    rv_pkg::t_fpga_inputs         fpga_inputs;
    rv_pkg::t_fpga_outputs        fpga_outputs;
    rv_pkg::t_mmio_regs           mmio_regs;
    rv_pkg::t_vga_outputs         vga_outputs;
    rv_pkg::t_vga_status          vga_status;

    //----------------------------------------------------------
    // Board clocks and reset
    //----------------------------------------------------------

    rv_button_reset_sync u_rv_button_reset_sync_ref (
        .clk          (MAX10_CLK1_50),
        .async_reset  (!KEY[0]),
        .rst          (rst_ref)
    );

    frog_de10_25mhz_pll u_frog_de10_25mhz_pll (
        .ref_clk_50MHz  (MAX10_CLK1_50),
        .rst            (rst_ref),
        .clk_25MHz      (clk_25MHz),
        .locked         (pixel_clock_locked)
    );

    rv_button_reset_sync u_rv_button_reset_sync_soc (
        .clk          (clk_25MHz),
        .async_reset  (!KEY[0] || !pixel_clock_locked),
        .rst          (rst_soc)
    );

    //----------------------------------------------------------
    // Board IO mapping
    //----------------------------------------------------------

    frog_de10_joystick u_frog_de10_joystick (
        .ref_clk_50MHz (MAX10_CLK1_50), .rst_ref (rst_ref),
        .clk (clk_25MHz), .rst (rst_soc),
        .joystick_x (fpga_inputs.joystick_x),
        .joystick_y (fpga_inputs.joystick_y)
    );

    frog_joystick_button u_frog_joystick_button (
        .clk (clk_25MHz),
        .rst (rst_soc),
        .button_n (JOYSTICK_SW_N),
        .pressed (fpga_inputs.joystick_pressed)
    );

    assign fpga_inputs.sw       = SW;
    assign fpga_inputs.key      = ~KEY;
    assign fpga_inputs.ps2_clk  = PS2_CLK;
    assign fpga_inputs.ps2_data = PS2_DAT;

    assign LEDR = fpga_outputs.ledr;
    assign HEX0 = fpga_outputs.hex0;
    assign HEX1 = fpga_outputs.hex1;
    assign HEX2 = fpga_outputs.hex2;
    assign HEX3 = fpga_outputs.hex3;
    assign HEX4 = fpga_outputs.hex4;
    assign HEX5 = fpga_outputs.hex5;

    assign VGA_R  = vga_outputs.r;
    assign VGA_G  = vga_outputs.g;
    assign VGA_B  = vga_outputs.b;
    assign VGA_HS = vga_outputs.hs;
    assign VGA_VS = vga_outputs.vs;

    // One packet endpoint permanently owns the physical UART pair. SW9 remains
    // an ordinary CPU-visible switch and has no UART control function.
    assign UART_TXD = packet_uart_tx;

    //----------------------------------------------------------
    // UART host/control connections
    //----------------------------------------------------------

    assign uart_mmio_resp.ready   = uart_mmio_req_valid;
    assign uart_mmio_resp.status  = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign uart_mmio_resp.rd_data = '0;

    uart_ctrl #(
        .CLKS_PER_BIT     (UART_CLKS_PER_BIT),
        .USE_HOST_MEMORY (1'b1)
    ) u_uart_ctrl (
        .clk                (clk_25MHz),
        .rst                (rst_soc),
        .uart_rx            (UART_RXD),
        .uart_tx            (packet_uart_tx),
        .mmio_req           (uart_mmio_req),
        .mmio_req_valid     (uart_mmio_req_valid),
        .mmio_resp          (uart_mmio_resp),
        .host_req          (uart_host_req),
        .host_req_valid    (uart_host_req_valid),
        .host_resp         (uart_host_resp),
        .application_input_req       (uart_application_input_req),
        .application_input_req_valid (uart_application_input_req_valid),
        .application_input_resp      (uart_application_input_resp),
        .crc_error_count    (uart_crc_error_count),
        .frame_error_count  (uart_frame_error_count)
    );

    rv_uart_host_ctrl u_rv_uart_host_ctrl (
        .clk                  (clk_25MHz),
        .rst                  (rst_soc),
        .uart_req             (uart_host_req),
        .uart_req_valid       (uart_host_req_valid),
        .uart_resp            (uart_host_resp),
        .host_mem_req        (host_mem_req),
        .host_mem_req_valid  (host_mem_req_valid),
        .host_mem_req_ready  (host_mem_req_ready),
        .host_mem_resp       (host_mem_resp),
        .debug_halt_ack       (debug_halt_ack),
        .debug_halt_req       (debug_halt_req),
        .debug_pc_rst         (debug_pc_rst)
    );

    //----------------------------------------------------------
    // CPU/platform instances and PS/2/VGA connections
    //----------------------------------------------------------

    rv_cpu u_rv_cpu (
        .clk                        (clk_25MHz),
        .rst                        (rst_soc),
        .debug_halt_req             (debug_halt_req),
        .debug_pc_rst               (debug_pc_rst),
        .debug_halt_ack             (debug_halt_ack),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .retire_Q104H               (retire_Q104H),
        .retire_valid_Q104H         (retire_valid_Q104H)
    );

    rv_memory_subsystem u_rv_memory_subsystem (
        .clk                        (clk_25MHz),
        .clk_25MHz                  (clk_25MHz),
        .rst                        (rst_soc),
        .rst_25MHz                  (rst_soc),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .host_mem_req              (host_mem_req),
        .fpga_inputs                (fpga_inputs),
        .application_input_host_req       (uart_application_input_req),
        .application_input_host_req_valid (uart_application_input_req_valid),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .host_mem_req_ready         (host_mem_req_ready),
        .host_mem_resp             (host_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status),
        .application_input_host_resp (uart_application_input_resp)
    );

    `FROG_ASSERT_KNOWN(fpga_uart_tx_known, clk_25MHz, rst_soc, UART_TXD)

endmodule
