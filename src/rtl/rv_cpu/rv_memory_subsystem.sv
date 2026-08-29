// Memory subsystem
//----------------------------------------------------------
// 1. Serve instruction fetch from IMEM.
// 2. Merge the core and debug/image-load access streams into one request.
// 3. Fan that request out to IMEM, DMEM, MMIO, and the VGA memory windows.
//----------------------------------------------------------
// One shaping and decode path serves both requesters, so the debug/image-load
// port reuses the whole load/store path instead of a private one. The debug
// protocol halts the CPU first, which is what keeps the two streams apart.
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
    input  rv_pkg::t_debug_mem_req       debug_mem_req,
    input  rv_pkg::t_fpga_inputs         fpga_inputs,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_req application_input_host_req,
    input  logic application_input_host_req_valid,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_req ps2_input_host_req,
    input  logic ps2_input_host_req_valid,

    output logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]   dmem_rd_data_Q104H,
    output rv_pkg::t_debug_mem_resp      debug_mem_resp,
    output rv_pkg::t_fpga_outputs        fpga_outputs,
    output rv_pkg::t_mmio_regs           mmio_regs,
    output rv_pkg::t_vga_outputs         vga_outputs,
    output rv_pkg::t_vga_status          vga_status,
    output uart_ctrl_pkg::t_uart_ctrl_application_input_resp application_input_host_resp,
    output uart_ctrl_pkg::t_uart_ctrl_application_input_resp ps2_input_host_resp
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    rv_pkg::t_core2mem_req  mem_req_Q103H;
    logic           mem_req_valid_Q103H;
    logic           ready_Q103H;
    logic           debug_req_valid;
    logic           debug_req_valid_Q104H;
    logic           core_resp_valid_Q104H;
    rv_pkg::t_core2mem_resp mem_resp_Q104H;

    rv_pkg::t_mem_word_req  imem_req_Q103H;
    rv_pkg::t_mem_word_req  dmem_req_Q103H;
    rv_pkg::t_mem_word_req  mmio_req_Q103H;
    rv_pkg::t_mem_word_req  vga_text_req_Q103H;
    rv_pkg::t_mem_word_req  vga_font_req_Q103H;

    logic [rv_pkg::RV_XLEN-1:0] imem_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] dmem_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] mmio_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] vga_text_rd_word_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] vga_font_rd_word_Q104H;
    rv_pkg::t_mmio_ps2_status   ps2_status;
    rv_pkg::t_mmio_ps2_pulses   ps2_pulses;
    rv_pkg::t_uart_application_input_status application_input_status;
    rv_pkg::t_uart_application_input_req    application_input_req;
    logic               ps2_pop;
    rv_pkg::t_ps2_fifo_entry    ps2_debug_rx_entry;
    logic               ps2_debug_rx_valid;
    logic [3:0]         ps2_debug_rx_bit_count;

    //----------------------------------------------------------
    // Requester arbitration
    //----------------------------------------------------------

    assign debug_req_valid = debug_mem_req.cmd != rv_pkg::MEM_CMD_NONE;

    // Mux for the active requester: debug wins, which is safe because the debug
    // protocol halts the CPU before it issues an access
    assign mem_req_Q103H.cmd       = debug_req_valid ? debug_mem_req.cmd
                                                     : core2dmem_req_Q103H.cmd;
    assign mem_req_Q103H.address   = debug_req_valid ? debug_mem_req.address
                                                     : core2dmem_req_Q103H.address;
    assign mem_req_Q103H.wr_data   = debug_req_valid ? debug_mem_req.wr_data
                                                     : core2dmem_req_Q103H.wr_data;
    assign mem_req_Q103H.byte_en   = debug_req_valid ? debug_mem_req.byte_en
                                                     : core2dmem_req_Q103H.byte_en;

    // Debug reads are raw words; sign extension is a CPU load property
    assign mem_req_Q103H.is_signed = debug_req_valid ? 1'b0
                                                     : core2dmem_req_Q103H.is_signed;

    assign mem_req_valid_Q103H = debug_req_valid || core2dmem_req_valid_Q103H;

    // The response advances with the core memory stage, so a held load keeps its
    // data. A debug access owns the path outright, because the CPU is halted.
    assign ready_Q103H = core2dmem_ready_Q103H || debug_req_valid;

    //----------------------------------------------------------
    // Load/store path
    //----------------------------------------------------------

    rv_ls u_rv_ls (
        .clk                     (clk),
        .rst                     (rst),
        .ready_Q103H             (ready_Q103H),
        .mem_req_Q103H           (mem_req_Q103H),
        .mem_req_valid_Q103H     (mem_req_valid_Q103H),
        .mem_req_is_debug_Q103H  (debug_req_valid),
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

    //----------------------------------------------------------
    // Memories and registers
    //----------------------------------------------------------

    rv_imem u_rv_imem (
        .clk                     (clk),
        .rst                     (rst),
        .ready_Q103H             (ready_Q103H),
        .imem_word_addr_Q100H    (imem_word_addr_Q100H),
        .imem_rd_en_Q100H        (imem_rd_en_Q100H),
        .req_Q103H               (imem_req_Q103H),
        .imem_instruction_Q101H  (imem_instruction_Q101H),
        .rd_word_Q104H           (imem_rd_word_Q104H)
    );

    rv_dmem_ram u_rv_dmem_ram (
        .clk            (clk),
        .rst            (rst),
        .ready_Q103H    (ready_Q103H),
        .req_Q103H      (dmem_req_Q103H),
        .rd_word_Q104H  (dmem_rd_word_Q104H)
    );

    rv_mmio u_rv_mmio (
        .clk            (clk),
        .rst            (rst),
        .ready_Q103H    (ready_Q103H),
        .req_Q103H      (mmio_req_Q103H),
        .fpga_inputs    (fpga_inputs),
        .vga_status     (vga_status),
        .ps2_status     (ps2_status),
        .application_input_status (application_input_status),
        .rd_word_Q104H  (mmio_rd_word_Q104H),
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
        .inject_req          (ps2_input_host_req),
        .inject_req_valid    (ps2_input_host_req_valid),
        .status              (ps2_status),
        .inject_resp         (ps2_input_host_resp),
        .debug_rx_entry      (ps2_debug_rx_entry),
        .debug_rx_valid      (ps2_debug_rx_valid),
        .debug_rx_bit_count  (ps2_debug_rx_bit_count)
    );

    rv_vga_subsystem u_rv_vga_subsystem (
        .clk                (clk),
        .clk_25MHz          (clk_25MHz),
        .rst                (rst),
        .rst_25MHz          (rst_25MHz),
        .ready_Q103H        (ready_Q103H),
        .text_req_Q103H     (vga_text_req_Q103H),
        .font_req_Q103H     (vga_font_req_Q103H),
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

    assign debug_mem_resp.rd_data = mem_resp_Q104H.rd_data;
    assign debug_mem_resp.status  = !debug_req_valid_Q104H ? rv_pkg::DEBUG_MEM_STATUS_IDLE :
                                    mem_resp_Q104H.error   ? rv_pkg::DEBUG_MEM_STATUS_ERROR :
                                                             rv_pkg::DEBUG_MEM_STATUS_DONE;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    // The debug response lands on the same stage as a core load response
    `DFF_RST_EN(debug_req_valid_Q104H, debug_req_valid, clk, ready_Q103H, rst, 1'b0)

    // Tracks whether the in-flight response belongs to the core, so the debug
    // ordering rule below is checkable
    `DFF_RST_EN(core_resp_valid_Q104H, core2dmem_req_valid_Q103H && !debug_req_valid,
                clk, ready_Q103H, rst, 1'b0)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(mem_req_valid_known, clk, rst, mem_req_valid_Q103H)
    `FROG_ASSERT_KNOWN(mem_debug_status_known, clk, rst, debug_mem_resp.status)
    `FROG_ASSERT_KNOWN(mem_ps2_status_known, clk, rst, ps2_status)
    `FROG_ASSERT_KNOWN(mem_uart_application_input_status_known, clk, rst,
                       application_input_status)

    // The halt protocol must keep the two requesters from colliding, because a
    // debug access wins and the core access would be dropped silently.
    `FROG_ASSERT_NEVER(mem_no_core_debug_collision, clk, rst,
                       debug_req_valid && core2dmem_req_valid_Q103H)

    // The debug controller (#22/#23) must let the memory stage drain after halt
    // before accessing memory, or it overwrites a held core response.
    `FROG_ASSERT_NEVER(mem_no_debug_over_core_response, clk, rst,
                       debug_req_valid && core_resp_valid_Q104H)

    `FROG_ASSERT(mem_resp_known_when_valid, clk, rst,
                 (mem_resp_Q104H.valid && !mem_resp_Q104H.error) |->
                     !$isunknown(mem_resp_Q104H.rd_data))

    `FROG_ASSERT_KNOWN(mem_vga_outputs_known, clk_25MHz, rst, vga_outputs)

endmodule
