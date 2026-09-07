// FROG RV32I SoC top for the Terasic DE10-Lite board.
// Binds board IO to the CPU/platform and supplies independent synchronized
// reset release for the 50 MHz system and 25 MHz VGA domains.

`include "../../../rtl/common/macros.svh"

module frog_cpu_de10_lite_top
#(
    parameter int UART_CLKS_PER_BIT = 434
) (
    input  logic       MAX10_CLK1_50,
    input  logic [9:0] SW,
    input  logic [1:0] KEY,

    input  logic       UART_RXD,
    output logic       UART_TXD,
    input  logic       PS2_CLK,
    input  logic       PS2_DAT,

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
    logic rst;
    logic rst_25MHz;
	 logic [11:0] joystick_adc_x;
	 logic [11:0] joystick_adc_y;

    logic                 debug_halt_req;
    logic                 debug_pc_rst;
    logic                 debug_halt_ack;
    rv_pkg::t_debug_mem_req       debug_mem_req;
    logic                 debug_mem_req_valid;
    rv_pkg::t_debug_mem_resp      debug_mem_resp;
    uart_ctrl_pkg::t_uart_ctrl_debug_req uart_debug_req;
    logic                 uart_debug_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_debug_resp uart_debug_resp;
    uart_ctrl_pkg::t_uart_ctrl_mmio_req  uart_mmio_req;
    logic                 uart_mmio_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_mmio_resp uart_mmio_resp;
    logic [15:0]          uart_crc_error_count;
    logic [15:0]          uart_frame_error_count;
    logic                 debug_uart_tx;
    logic                 terminal_uart_tx;
    logic                 debug_uart_rst;
    (* ASYNC_REG = "TRUE" *) logic uart_terminal_mode_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) logic uart_terminal_mode_sync_Q2H;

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

    rv_button_reset_sync u_rv_button_reset_sync_cpu (
        .clk          (MAX10_CLK1_50),
        .async_reset  (!KEY[0]),
        .rst          (rst)
    );

    frog_de10_25mhz_pll u_frog_de10_25mhz_pll (
        .ref_clk_50MHz  (MAX10_CLK1_50),
        .rst            (rst),
        .clk_25MHz      (clk_25MHz),
        .locked         (pixel_clock_locked)
    );

    rv_button_reset_sync u_rv_button_reset_sync_pixel (
        .clk          (clk_25MHz),
        .async_reset  (!KEY[0] || !pixel_clock_locked),
        .rst          (rst_25MHz)
    );

	//----------------------------------------------------------
	// Joystick ADC
	//----------------------------------------------------------

	frog_joystick_adc u_frog_joystick_adc (
		 .CLOCK (MAX10_CLK1_50),
		 .RESET (rst),
		 .CH0   (joystick_adc_x),
		 .CH1   (joystick_adc_y),
		 .CH2   (),
		 .CH3   (),
		 .CH4   (),
		 .CH5   (),
		 .CH6   (),
		 .CH7   ()
	);

    //----------------------------------------------------------
    // Board IO mapping
    //----------------------------------------------------------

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

    // SW9 selects which complete protocol endpoint owns the physical pair:
    // 0 = packet debug/control, 1 = CPU-visible raw terminal bytes.
    assign UART_TXD = uart_terminal_mode_sync_Q2H ? terminal_uart_tx : debug_uart_tx;
    assign debug_uart_rst = rst || uart_terminal_mode_sync_Q2H;

    // FROG_RTL_EXCEPTION: cdc - the asynchronous board switch is observed
    // through a direct two-stage synchronizer before it selects/reset UART logic.
    always_ff @(posedge MAX10_CLK1_50) begin
        if (rst) begin
            uart_terminal_mode_meta_Q1H <= 1'b0;
            uart_terminal_mode_sync_Q2H <= 1'b0;
        end else begin
            uart_terminal_mode_meta_Q1H <= SW[9];
            uart_terminal_mode_sync_Q2H <= uart_terminal_mode_meta_Q1H;
        end
    end

    //----------------------------------------------------------
    // UART/debug connections
    //----------------------------------------------------------

    assign uart_mmio_resp.ready   = uart_mmio_req_valid;
    assign uart_mmio_resp.status  = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign uart_mmio_resp.rd_data = '0;

    uart_ctrl #(
        .CLKS_PER_BIT     (UART_CLKS_PER_BIT),
        .USE_DEBUG_MEMORY (1'b1)
    ) u_uart_ctrl (
        .clk                (MAX10_CLK1_50),
        .rst                (debug_uart_rst),
        .uart_rx            (UART_RXD),
        .uart_tx            (debug_uart_tx),
        .mmio_req           (uart_mmio_req),
        .mmio_req_valid     (uart_mmio_req_valid),
        .mmio_resp          (uart_mmio_resp),
        .debug_req          (uart_debug_req),
        .debug_req_valid    (uart_debug_req_valid),
        .debug_resp         (uart_debug_resp),
        .crc_error_count    (uart_crc_error_count),
        .frame_error_count  (uart_frame_error_count)
    );

    rv_uart_debug_ctrl u_rv_uart_debug_ctrl (
        .clk                  (MAX10_CLK1_50),
        .rst                  (debug_uart_rst),
        .uart_req             (uart_debug_req),
        .uart_req_valid       (uart_debug_req_valid),
        .uart_resp            (uart_debug_resp),
        .debug_mem_req        (debug_mem_req),
        .debug_mem_req_valid  (debug_mem_req_valid),
        .debug_mem_resp       (debug_mem_resp),
        .debug_halt_ack       (debug_halt_ack),
        .debug_halt_req       (debug_halt_req),
        .debug_pc_rst         (debug_pc_rst)
    );

    //----------------------------------------------------------
    // CPU/platform instances and PS/2/VGA connections
    //----------------------------------------------------------

    rv_cpu u_rv_cpu (
        .clk                        (MAX10_CLK1_50),
        .rst                        (rst),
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

    rv_memory_subsystem #(
        .UART_CLKS_PER_BIT (UART_CLKS_PER_BIT)
    ) u_rv_memory_subsystem (
        .clk                        (MAX10_CLK1_50),
        .clk_25MHz                  (clk_25MHz),
        .rst                        (rst),
        .rst_25MHz                  (rst_25MHz),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .debug_mem_req              (debug_mem_req),
        .fpga_inputs                (fpga_inputs),
        .uart_terminal_active       (uart_terminal_mode_sync_Q2H),
        .uart_terminal_rx           (UART_RXD),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .debug_mem_resp             (debug_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status),
        .uart_terminal_tx           (terminal_uart_tx)
    );

    `FROG_ASSERT_KNOWN(fpga_uart_mode_known, MAX10_CLK1_50, rst,
                       uart_terminal_mode_sync_Q2H)
    `FROG_ASSERT_KNOWN(fpga_uart_tx_known, MAX10_CLK1_50, rst, UART_TXD)

endmodule
