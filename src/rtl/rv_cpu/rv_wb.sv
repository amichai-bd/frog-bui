// Writeback stage (Q104H)
//----------------------------------------------------------
// 1. Select the final writeback value for the destination register.
// 2. Suppress writes to x0 and writes from non-committed payloads.
// 3. Build the committed retire record for DV observation.
//----------------------------------------------------------
// Control qualifies commit through `t_wb_ctrl`; this module only shapes the
// values that a qualified commit publishes.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_wb
(
    input  logic                 clk,
    input  logic                 rst,
    input  rv_pkg::t_wb_ctrl             ctrl,
    input  logic [rv_pkg::RV_ADDR_W-1:0] pc_Q104H,
    input  logic [rv_pkg::RV_INSN_W-1:0] instruction_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0]   pre_wb_data_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0]   dmem_rd_data_Q104H,
    input  rv_pkg::t_csr_trace          csr_trace_Q104H,
    input  rv_pkg::t_core2mem_req        core2dmem_req_Q104H,
    input  logic                 core2dmem_req_valid_Q104H,

    output rv_pkg::t_wb2rf_req           wb2rf_req_Q104H,
    output rv_pkg::t_retire              retire_Q104H,
    output logic                 retire_valid_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [rv_pkg::RV_XLEN-1:0] wb_data_Q104H;
    logic               rd_is_x0_Q104H;
    logic               reg_write_en_Q104H;
    logic               mem_read_Q104H;
    logic               mem_write_Q104H;

    //----------------------------------------------------------
    // Writeback data selection
    //----------------------------------------------------------

    // Mux for the writeback data: a load takes the memory response, every other
    // source was already selected into `pre_wb_data_Q104H` by rv_ma
    assign wb_data_Q104H = (ctrl.sel_wb_Q104H == rv_pkg::WB_SEL_MEM) ? dmem_rd_data_Q104H :
                                                               pre_wb_data_Q104H;

    //----------------------------------------------------------
    // Register writeback request
    //----------------------------------------------------------

    // x0 is hardwired to zero, so it never accepts a write
    assign rd_is_x0_Q104H     = ctrl.rd_Q104H == rv_pkg::RV_REG_ZERO;
    assign reg_write_en_Q104H = ctrl.reg_write_en_Q104H && !rd_is_x0_Q104H;

    assign wb2rf_req_Q104H.reg_write_en_Q104H = reg_write_en_Q104H;
    assign wb2rf_req_Q104H.rd_Q104H           = ctrl.rd_Q104H;
    assign wb2rf_req_Q104H.wb_data_Q104H      = wb_data_Q104H;

    //----------------------------------------------------------
    // Retire record
    //----------------------------------------------------------

    // Control already qualified commit, this module just publishes the record
    assign retire_valid_Q104H = ctrl.retire_valid_Q104H;

    assign mem_read_Q104H  = core2dmem_req_valid_Q104H &&
                             (core2dmem_req_Q104H.cmd == rv_pkg::MEM_CMD_READ);
    assign mem_write_Q104H = core2dmem_req_valid_Q104H &&
                             (core2dmem_req_Q104H.cmd == rv_pkg::MEM_CMD_WRITE);

    assign retire_Q104H.pc          = pc_Q104H;
    assign retire_Q104H.instruction = instruction_Q104H;

    // A store still carries an rd field, so the register fields are zeroed unless
    // the instruction really writes, keeping the record deterministic to compare
    assign retire_Q104H.rf_write_en = reg_write_en_Q104H;
    assign retire_Q104H.rf_rd       = reg_write_en_Q104H ? ctrl.rd_Q104H : '0;
    assign retire_Q104H.rf_data     = reg_write_en_Q104H ? wb_data_Q104H : '0;

    // Memory effect fields describe the access, so an instruction that made no
    // access publishes zeros instead of the stale staged request
    assign retire_Q104H.mem_valid   = core2dmem_req_valid_Q104H;
    assign retire_Q104H.mem_write   = mem_write_Q104H;
    assign retire_Q104H.mem_addr    = core2dmem_req_valid_Q104H ? core2dmem_req_Q104H.address : '0;
    assign retire_Q104H.mem_byte_en = core2dmem_req_valid_Q104H ? core2dmem_req_Q104H.byte_en : '0;
    assign retire_Q104H.mem_wdata   = mem_write_Q104H ? core2dmem_req_Q104H.wr_data : '0;
    assign retire_Q104H.mem_rdata   = mem_read_Q104H ? dmem_rd_data_Q104H : '0;

    assign retire_Q104H.csr_valid = csr_trace_Q104H.valid;
    assign retire_Q104H.csr_write = csr_trace_Q104H.write;
    assign retire_Q104H.csr_addr  = csr_trace_Q104H.valid ? csr_trace_Q104H.addr : '0;
    assign retire_Q104H.csr_rdata = csr_trace_Q104H.valid ? csr_trace_Q104H.rd_data : '0;
    assign retire_Q104H.csr_wdata = csr_trace_Q104H.write ? csr_trace_Q104H.wr_data : '0;

    assign retire_Q104H.trap       = ctrl.trap_Q104H;
    assign retire_Q104H.trap_cause = ctrl.trap_cause_Q104H;

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(wb_sel_known, clk, rst, ctrl.sel_wb_Q104H)
    `FROG_ASSERT_KNOWN(wb_retire_valid_known, clk, rst, retire_valid_Q104H)
    `FROG_ASSERT_NEVER(wb_no_x0_write, clk, rst,
                       wb2rf_req_Q104H.reg_write_en_Q104H && rd_is_x0_Q104H)
    `FROG_ASSERT_NEVER(wb_no_write_without_retire, clk, rst,
                       wb2rf_req_Q104H.reg_write_en_Q104H && !retire_valid_Q104H)
    `FROG_ASSERT(wb_retire_fields_known, clk, rst,
                 retire_valid_Q104H |-> !$isunknown({retire_Q104H.pc,
                                                     retire_Q104H.instruction,
                                                     retire_Q104H.rf_write_en,
                                                     retire_Q104H.rf_rd,
                                                     retire_Q104H.rf_data}))

    // A published memory effect must carry byte lanes and one direction.
    `FROG_ASSERT(wb_retire_mem_effect_legal, clk, rst,
                 retire_Q104H.mem_valid |->
                     ((retire_Q104H.mem_byte_en != rv_pkg::MEM_BYTE_EN_NONE) &&
                      (mem_read_Q104H != mem_write_Q104H)))

endmodule
