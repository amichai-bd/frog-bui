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
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,
    input  t_wb_ctrl             ctrl,
    input  logic [RV_ADDR_W-1:0] pc_Q104H,
    input  logic [RV_INSN_W-1:0] instruction_Q104H,
    input  logic [RV_ADDR_W-1:0] pc_plus4_Q104H,
    input  logic [RV_XLEN-1:0]   alu_out_Q104H,
    input  logic [RV_XLEN-1:0]   csr_rd_data_Q104H,
    input  logic [RV_XLEN-1:0]   dmem_rd_data_Q104H,

    output t_wb2rf_req           wb2rf_req_Q104H,
    output t_retire              retire_Q104H,
    output logic                 retire_valid_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [RV_XLEN-1:0] wb_data_Q104H;
    logic               rd_is_x0_Q104H;
    logic               reg_write_en_Q104H;

    //----------------------------------------------------------
    // Writeback data selection
    //----------------------------------------------------------

    // Load and CSR sources are wired here so issues #14 and #15 only have to
    // make the decoder select them; today only WB_SEL_ALU is ever produced.
    always_comb begin
        unique case (ctrl.sel_wb_Q104H)
            WB_SEL_ALU:      wb_data_Q104H = alu_out_Q104H;
            WB_SEL_MEM:      wb_data_Q104H = dmem_rd_data_Q104H;
            WB_SEL_PC_PLUS4: wb_data_Q104H = pc_plus4_Q104H;
            WB_SEL_CSR:      wb_data_Q104H = csr_rd_data_Q104H;
            default:         wb_data_Q104H = '0;  // WB_SEL_NONE
        endcase
    end

    //----------------------------------------------------------
    // Register writeback request
    //----------------------------------------------------------

    // x0 is architecturally hardwired to zero, so it never accepts a write.
    assign rd_is_x0_Q104H     = ctrl.rd_Q104H == RV_REG_ZERO;
    assign reg_write_en_Q104H = ctrl.reg_write_en_Q104H && !rd_is_x0_Q104H;

    assign wb2rf_req_Q104H.reg_write_en_Q104H = reg_write_en_Q104H;
    assign wb2rf_req_Q104H.rd_Q104H           = ctrl.rd_Q104H;
    assign wb2rf_req_Q104H.wb_data_Q104H      = wb_data_Q104H;

    //----------------------------------------------------------
    // Retire record
    //----------------------------------------------------------

    assign retire_valid_Q104H = ctrl.retire_valid_Q104H;

    // Memory effect and trap fields stay zero until issues #14 and #15 add the
    // memory subsystem and trap contract.
    assign retire_Q104H.pc          = pc_Q104H;
    assign retire_Q104H.instruction = instruction_Q104H;
    assign retire_Q104H.rf_write_en = reg_write_en_Q104H;
    assign retire_Q104H.rf_rd       = ctrl.rd_Q104H;
    assign retire_Q104H.rf_data     = wb_data_Q104H;
    assign retire_Q104H.mem_valid   = 1'b0;
    assign retire_Q104H.mem_write   = 1'b0;
    assign retire_Q104H.mem_addr    = '0;
    assign retire_Q104H.mem_wdata   = '0;
    assign retire_Q104H.mem_rdata   = dmem_rd_data_Q104H;
    assign retire_Q104H.mem_byte_en = '0;
    assign retire_Q104H.trap        = 1'b0;
    assign retire_Q104H.trap_cause  = '0;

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

endmodule
