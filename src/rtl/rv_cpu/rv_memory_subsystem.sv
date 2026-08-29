// Memory subsystem
//----------------------------------------------------------
// 1. Serve instruction fetch from IMEM.
// 2. Keep core and host/image-load access streams independently shaped.
// 3. Fan both streams out to IMEM, DMEM, MMIO, and the VGA memory windows.
//----------------------------------------------------------
// Host access uses independent storage/MMIO ports. IMEM data access shares the
// fetch RAM's second physical port, so a host beat waits only when the CPU is
// simultaneously loading from IMEM; the CPU pipeline itself is never halted.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_memory_subsystem
(
    input  logic                 clk,
    input  logic                 clk_25MHz,
    input  logic                 rst,
    input  logic                 rst_25MHz,

    input  logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H,
    input  logic                 imem_rd_en_Q100H,
    input  rv_pkg::t_core2mem_req        core2dmem_req_Q103H,
    input  logic                 core2dmem_req_valid_Q103H,
    input  logic                 core2dmem_ready_Q103H,
    input  rv_pkg::t_host_mem_req       host_mem_req,
    input  rv_pkg::t_fpga_inputs         fpga_inputs,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_req application_input_host_req,
    input  logic application_input_host_req_valid,

    output logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]   dmem_rd_data_Q104H,
    output logic                         host_mem_req_ready,
    output rv_pkg::t_host_mem_resp      host_mem_resp,
    output rv_pkg::t_fpga_outputs        fpga_outputs,
    output rv_pkg::t_mmio_regs           mmio_regs,
    output rv_pkg::t_vga_outputs         vga_outputs,
    output rv_pkg::t_vga_status          vga_status,
    output uart_ctrl_pkg::t_uart_ctrl_application_input_resp application_input_host_resp
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    rv_pkg::t_core2mem_req  host_core_req;
    logic           host_req_valid;
    logic           host_req_accepted;
    logic           host_port_conflict;
    rv_pkg::t_mem_region host_region;
    rv_pkg::t_mem_region core_region_Q103H;
    rv_pkg::t_core2mem_resp mem_resp_Q104H;
    rv_pkg::t_core2mem_resp host_mem_resp_Q104H;

    rv_pkg::t_mem_word_req  imem_req_Q103H;
    rv_pkg::t_mem_word_req  dmem_req_Q103H;
    rv_pkg::t_mem_word_req  mmio_req_Q103H;
    rv_pkg::t_mem_word_req  vga_text_req_Q103H;
    rv_pkg::t_mem_word_req  vga_font_req_Q103H;
    rv_pkg::t_mem_word_req  host_imem_req;
    rv_pkg::t_mem_word_req  host_dmem_req;
    rv_pkg::t_mem_word_req  host_mmio_req;
    rv_pkg::t_mem_word_req  host_vga_text_req;
    rv_pkg::t_mem_word_req  host_vga_font_req;
    rv_pkg::t_mem_word_req  selected_vga_text_req_Q103H;
    rv_pkg::t_mem_word_req  selected_vga_font_req_Q103H;

    logic [rv_pkg::RV_XLEN-1:0] imem_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] dmem_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] mmio_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] vga_text_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] vga_font_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] host_imem_rd_word;
    logic [rv_pkg::RV_XLEN-1:0] host_dmem_rd_word;
    logic [rv_pkg::RV_XLEN-1:0] host_mmio_rd_word;
    logic [rv_pkg::RV_XLEN-1:0] host_vga_text_rd_word;
    logic [rv_pkg::RV_XLEN-1:0] host_vga_font_rd_word;
    rv_pkg::t_mmio_ps2_status   ps2_status;
    rv_pkg::t_mmio_ps2_pulses   ps2_pulses;
    rv_pkg::t_uart_application_input_status application_input_status;
    rv_pkg::t_uart_application_input_req    application_input_req;
    logic               ps2_pop;
    rv_pkg::t_ps2_fifo_entry    ps2_debug_rx_entry;
    logic               ps2_debug_rx_valid;
    logic [3:0]         ps2_debug_rx_bit_count;

    //----------------------------------------------------------
    // Host request acceptance
    //----------------------------------------------------------

    assign host_req_valid = host_mem_req.cmd != rv_pkg::MEM_CMD_NONE;
    assign host_region = host_req_valid ? rv_pkg::mem_region_from_addr(host_mem_req.address)
                                          : rv_pkg::MEM_REGION_NONE;
    assign core_region_Q103H = core2dmem_req_valid_Q103H ?
                               rv_pkg::mem_region_from_addr(core2dmem_req_Q103H.address) :
                               rv_pkg::MEM_REGION_NONE;
    assign host_port_conflict = core2dmem_req_valid_Q103H &&
        (host_region == core_region_Q103H) &&
        (((host_region == rv_pkg::MEM_REGION_IMEM) ||
          (host_region == rv_pkg::MEM_REGION_VGA_TEXT) ||
          (host_region == rv_pkg::MEM_REGION_VGA_FONT)) ||
         (host_mem_req.address[rv_pkg::RV_ADDR_W-1:2] ==
          core2dmem_req_Q103H.address[rv_pkg::RV_ADDR_W-1:2]));
    assign host_mem_req_ready = !host_req_valid || !host_port_conflict;
    assign host_req_accepted = host_req_valid && host_mem_req_ready;

    // Host reads are raw words; sign extension remains a CPU load property.
    assign host_core_req.cmd       = host_mem_req.cmd;
    assign host_core_req.address   = host_mem_req.address;
    assign host_core_req.wr_data   = host_mem_req.wr_data;
    assign host_core_req.byte_en   = host_mem_req.byte_en;
    assign host_core_req.is_signed = 1'b0;

    // IMEM data and VGA CPU-side ports serialize only when both requesters
    // select the same physical port; all other host traffic remains parallel.
    assign selected_vga_text_req_Q103H = host_vga_text_req.rd_en || host_vga_text_req.wr_en ?
                                         host_vga_text_req : vga_text_req_Q103H;
    assign selected_vga_font_req_Q103H = host_vga_font_req.rd_en || host_vga_font_req.wr_en ?
                                         host_vga_font_req : vga_font_req_Q103H;

    //----------------------------------------------------------
    // Load/store path
    //----------------------------------------------------------

    rv_ls u_rv_ls (
        .clk                     (clk),
        .rst                     (rst),
        .ready_Q103H             (core2dmem_ready_Q103H),
        .mem_req_Q103H           (core2dmem_req_Q103H),
        .mem_req_valid_Q103H     (core2dmem_req_valid_Q103H),
        .mem_req_is_host_Q103H   (1'b0),
        .imem_rd_word_Q104H      (imem_rd_word_Q104H),
        .dmem_rd_word_Q104H      (dmem_rd_word_Q104H),
        .mmio_rd_word_Q104H      (mmio_rd_word_Q104H),
        .vga_text_rd_word_Q104H  (vga_text_rd_word_Q104H),
        .vga_font_rd_word_Q104H  (vga_font_rd_word_Q104H),
        .imem_req_Q103H          (imem_req_Q103H),
        .dmem_req_Q103H          (dmem_req_Q103H),
        .mmio_req_Q103H          (mmio_req_Q103H),
        .vga_text_req_Q103H      (vga_text_req_Q103H),
        .vga_font_req_Q103H      (vga_font_req_Q103H),
        .mem_resp_Q104H          (mem_resp_Q104H)
    );

    rv_ls u_rv_ls_host (
        .clk                     (clk),
        .rst                     (rst),
        .ready_Q103H             (1'b1),
        .mem_req_Q103H           (host_core_req),
        .mem_req_valid_Q103H     (host_req_accepted),
        .mem_req_is_host_Q103H   (1'b1),
        .imem_rd_word_Q104H      (host_imem_rd_word),
        .dmem_rd_word_Q104H      (host_dmem_rd_word),
        .mmio_rd_word_Q104H      (host_mmio_rd_word),
        .vga_text_rd_word_Q104H  (host_vga_text_rd_word),
        .vga_font_rd_word_Q104H  (host_vga_font_rd_word),
        .imem_req_Q103H          (host_imem_req),
        .dmem_req_Q103H          (host_dmem_req),
        .mmio_req_Q103H          (host_mmio_req),
        .vga_text_req_Q103H      (host_vga_text_req),
        .vga_font_req_Q103H      (host_vga_font_req),
        .mem_resp_Q104H          (host_mem_resp_Q104H)
    );

    //----------------------------------------------------------
    // Memories and registers
    //----------------------------------------------------------

    rv_imem u_rv_imem (
        .clk                     (clk),
        .rst                     (rst),
        .ready_Q103H             (core2dmem_ready_Q103H),
        .imem_word_addr_Q100H    (imem_word_addr_Q100H),
        .imem_rd_en_Q100H        (imem_rd_en_Q100H),
        .req_Q103H               (imem_req_Q103H),
        .host_req                (host_imem_req),
        .imem_instruction_Q101H  (imem_instruction_Q101H),
        .rd_word_Q104H           (imem_rd_word_Q104H),
        .host_rd_word            (host_imem_rd_word)
    );

    rv_dmem_ram u_rv_dmem_ram (
        .clk            (clk),
        .rst            (rst),
        .ready_Q103H    (core2dmem_ready_Q103H),
        .req_Q103H      (dmem_req_Q103H),
        .host_req       (host_dmem_req),
        .rd_word_Q104H  (dmem_rd_word_Q104H),
        .host_rd_word   (host_dmem_rd_word)
    );

    rv_mmio u_rv_mmio (
        .clk            (clk),
        .rst            (rst),
        .ready_Q103H    (core2dmem_ready_Q103H),
        .req_Q103H      (mmio_req_Q103H),
        .host_req       (host_mmio_req),
        .fpga_inputs    (fpga_inputs),
        .vga_status     (vga_status),
        .ps2_status     (ps2_status),
        .application_input_status (application_input_status),
        .rd_word_Q104H  (mmio_rd_word_Q104H),
        .host_rd_word   (host_mmio_rd_word),
        .fpga_outputs   (fpga_outputs),
        .mmio_regs      (mmio_regs),
        .ps2_pulses     (ps2_pulses),
        .ps2_pop        (ps2_pop),
        .application_input_req (application_input_req)
    );

    uart_application_input u_uart_application_input (
        .clk             (clk),
        .rst             (rst),
        .host_req        (application_input_host_req),
        .host_req_valid  (application_input_host_req_valid),
        .host_resp       (application_input_host_resp),
        .cpu_req         (application_input_req),
        .cpu_status      (application_input_status)
    );

    ps2_keyboard u_ps2_keyboard (
        .clk                 (clk),
        .rst                 (rst),
        .enable              (mmio_regs.ps2_enable),
        .ps2_clk             (fpga_inputs.ps2_clk),
        .ps2_data            (fpga_inputs.ps2_data),
        .pop_entry           (ps2_pop),
        .control_pulses      (ps2_pulses),
        .status              (ps2_status),
        .debug_rx_entry      (ps2_debug_rx_entry),
        .debug_rx_valid      (ps2_debug_rx_valid),
        .debug_rx_bit_count  (ps2_debug_rx_bit_count)
    );

    rv_vga_subsystem u_rv_vga_subsystem (
        .clk                (clk),
        .clk_25MHz          (clk_25MHz),
        .rst                (rst),
        .rst_25MHz          (rst_25MHz),
        .ready_Q103H        (core2dmem_ready_Q103H),
        .text_req_Q103H     (selected_vga_text_req_Q103H),
        .font_req_Q103H     (selected_vga_font_req_Q103H),
        .text_color         (mmio_regs.vga_text_color[7:0]),
        .text_rd_word_Q104H (vga_text_rd_word_Q104H),
        .font_rd_word_Q104H (vga_font_rd_word_Q104H),
        .vga_outputs        (vga_outputs),
        .vga_status         (vga_status)
    );

    //----------------------------------------------------------
    // Responses
    //----------------------------------------------------------

    assign dmem_rd_data_Q104H = mem_resp_Q104H.rd_data;
    assign host_vga_text_rd_word = vga_text_rd_word_Q104H;
    assign host_vga_font_rd_word = vga_font_rd_word_Q104H;

    assign host_mem_resp.rd_data = host_mem_resp_Q104H.rd_data;
    assign host_mem_resp.status  = !host_mem_resp_Q104H.valid ? rv_pkg::HOST_MEM_STATUS_IDLE :
                                    host_mem_resp_Q104H.error  ? rv_pkg::HOST_MEM_STATUS_ERROR :
                                                                 rv_pkg::HOST_MEM_STATUS_DONE;

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(mem_core_req_valid_known, clk, rst, core2dmem_req_valid_Q103H)
    `FROG_ASSERT_KNOWN(mem_host_req_valid_known, clk, rst, host_req_valid)
    `FROG_ASSERT_KNOWN(mem_host_status_known, clk, rst, host_mem_resp.status)
    `FROG_ASSERT_KNOWN(mem_ps2_status_known, clk, rst, ps2_status)
    `FROG_ASSERT_KNOWN(mem_uart_application_input_status_known, clk, rst,
                       application_input_status)

    `FROG_ASSERT(mem_host_accepts_when_ready, clk, rst,
                 (host_req_valid && host_mem_req_ready) |-> host_req_accepted)

    `FROG_ASSERT_NEVER(mem_no_shared_host_port_collision, clk, rst,
                       host_req_accepted &&
                       host_port_conflict)

    `FROG_ASSERT(mem_resp_known_when_valid, clk, rst,
                 (mem_resp_Q104H.valid && !mem_resp_Q104H.error) |->
                     !$isunknown(mem_resp_Q104H.rd_data))

    `FROG_ASSERT_KNOWN(mem_vga_outputs_known, clk_25MHz, rst, vga_outputs)

endmodule
