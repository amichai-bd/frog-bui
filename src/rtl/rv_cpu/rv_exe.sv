// Execute stage (Q102H to Q103H)
//----------------------------------------------------------
// 1. Select ALU operands from register, immediate, PC, or zero sources.
// 2. Compute the ALU result and branch condition.
// 3. Register execute payloads for the memory/writeback side.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_exe
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,
    input  t_exe_ctrl            ctrl,
    input  logic [RV_ADDR_W-1:0] pc_Q102H,
    input  logic [RV_XLEN-1:0]   reg_data1_Q102H,
    input  logic [RV_XLEN-1:0]   reg_data2_Q102H,
    input  logic [RV_XLEN-1:0]   imm_Q102H,
    input  logic [RV_INSN_W-1:0] instruction_Q102H,
    input  logic [RV_XLEN-1:0]   wb_data_Q103H,
    input  logic [RV_XLEN-1:0]   wb_data_Q104H,
    input  t_csr_resp            csr_resp_Q102H,

    output logic                 branch_cond_met_Q102H,
    output logic [RV_ADDR_W-1:0] branch_target_Q102H,
    output logic [RV_ADDR_W-1:0] pc_Q103H,
    output logic [RV_INSN_W-1:0] instruction_Q103H,
    output logic [RV_ADDR_W-1:0] pc_plus4_Q103H,
    output logic [RV_XLEN-1:0]   alu_out_Q103H,
    output logic [RV_XLEN-1:0]   csr_wr_data_Q102H,
    output logic [RV_XLEN-1:0]   csr_rd_data_Q103H,
    output logic [RV_XLEN-1:0]   dmem_wr_data_Q103H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    localparam logic [RV_ADDR_W-1:0] PC_INCREMENT =
        {{(RV_ADDR_W-3){1'b0}}, 3'b100};
    localparam logic [RV_XLEN-1:0] ALU_TRUE_VALUE =
        {{(RV_XLEN-1){1'b0}}, 1'b1};

    logic [RV_XLEN-1:0]   alu_in1_Q102H;
    logic [RV_XLEN-1:0]   alu_in2_Q102H;
    logic [RV_XLEN-1:0]   alu_result_Q102H;
    logic [RV_ADDR_W-1:0] pc_plus4_Q102H;
    logic [RV_XLEN-1:0]   csr_imm_data_Q102H;

    //----------------------------------------------------------
    // ALU helper functions
    //----------------------------------------------------------

    function automatic logic [RV_XLEN-1:0] alu_result_from_op(
        input t_alu_op              alu_op,
        input logic [RV_XLEN-1:0]   alu_in1,
        input logic [RV_XLEN-1:0]   alu_in2
    );
        unique case (alu_op)
            ALU_ADD:    alu_result_from_op = alu_in1 + alu_in2;
            ALU_SUB:    alu_result_from_op = alu_in1 - alu_in2;
            ALU_SLL:    alu_result_from_op = alu_in1 << alu_in2[4:0];
            ALU_SLT:    alu_result_from_op =
                ($signed(alu_in1) < $signed(alu_in2)) ? ALU_TRUE_VALUE :
                                                         '0;
            ALU_SLTU:   alu_result_from_op =
                (alu_in1 < alu_in2) ? ALU_TRUE_VALUE :
                                      '0;
            ALU_XOR:    alu_result_from_op = alu_in1 ^ alu_in2;
            ALU_SRL:    alu_result_from_op = alu_in1 >> alu_in2[4:0];
            ALU_SRA:    alu_result_from_op = $signed(alu_in1) >>> alu_in2[4:0];
            ALU_OR:     alu_result_from_op = alu_in1 | alu_in2;
            ALU_AND:    alu_result_from_op = alu_in1 & alu_in2;
            ALU_PASS_A: alu_result_from_op = alu_in1;
            ALU_PASS_B: alu_result_from_op = alu_in2;
            default:    alu_result_from_op = alu_in1 + alu_in2;
        endcase
    endfunction

    //----------------------------------------------------------
    // Branch helper functions
    //----------------------------------------------------------

    function automatic logic branch_condition_from_kind(
        input t_branch_kind        branch_kind,
        input logic [RV_XLEN-1:0]  branch_in1,
        input logic [RV_XLEN-1:0]  branch_in2
    );
        unique case (branch_kind)
            BRANCH_BEQ:    branch_condition_from_kind = branch_in1 == branch_in2;
            BRANCH_BNE:    branch_condition_from_kind = branch_in1 != branch_in2;
            BRANCH_BLT:    branch_condition_from_kind =
                $signed(branch_in1) < $signed(branch_in2);
            BRANCH_BGE:    branch_condition_from_kind =
                $signed(branch_in1) >= $signed(branch_in2);
            BRANCH_BLTU:   branch_condition_from_kind = branch_in1 < branch_in2;
            BRANCH_BGEU:   branch_condition_from_kind = branch_in1 >= branch_in2;
            BRANCH_ALWAYS: branch_condition_from_kind = 1'b1;
            default:       branch_condition_from_kind = 1'b0;
        endcase
    endfunction

    //----------------------------------------------------------
    // ALU logic
    //----------------------------------------------------------

    // Forwarding inputs are part of the interface; issue #13 owns forwarding use.
    // The issue #12 baseline selects only the raw register/PC/immediate sources.
    assign alu_in1_Q102H = (ctrl.sel_alu_in1_Q102H == ALU_SEL_PC)   ? pc_Q102H :
                           (ctrl.sel_alu_in1_Q102H == ALU_SEL_ZERO) ? '0 :
                                                                       reg_data1_Q102H;

    assign alu_in2_Q102H = (ctrl.sel_alu_in2_Q102H == ALU_SEL_IMM)  ? imm_Q102H :
                           (ctrl.sel_alu_in2_Q102H == ALU_SEL_ZERO) ? '0 :
                                                                       reg_data2_Q102H;

    assign alu_result_Q102H = alu_result_from_op(
        ctrl.alu_op_Q102H,
        alu_in1_Q102H,
        alu_in2_Q102H
    );

    //----------------------------------------------------------
    // Branch and CSR logic
    //----------------------------------------------------------

    assign branch_cond_met_Q102H = branch_condition_from_kind(
        ctrl.branch_kind_Q102H,
        reg_data1_Q102H,
        reg_data2_Q102H
    );

    assign branch_target_Q102H = pc_Q102H + imm_Q102H;
    assign pc_plus4_Q102H     = pc_Q102H + PC_INCREMENT;

    // CSR write data is prepared here; the CSR block itself is deferred.
    assign csr_imm_data_Q102H = {{(RV_XLEN-5){1'b0}}, ctrl.csr_imm_Q102H};
    assign csr_wr_data_Q102H  = ctrl.csr_imm_en_Q102H ? csr_imm_data_Q102H :
                                                           reg_data1_Q102H;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_RST(pc_Q103H, pc_Q102H, clk, rst)
    `DFF_RST(instruction_Q103H, instruction_Q102H, clk, rst)
    `DFF_RST(pc_plus4_Q103H, pc_plus4_Q102H, clk, rst)
    `DFF_RST(alu_out_Q103H, alu_result_Q102H, clk, rst)
    `DFF_RST(csr_rd_data_Q103H, csr_resp_Q102H.rd_data, clk, rst)
    `DFF_RST(dmem_wr_data_Q103H, reg_data2_Q102H, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(exe_alu_op_known, clk, rst, ctrl.alu_op_Q102H)
    `FROG_ASSERT_KNOWN(exe_alu_result_known, clk, rst, alu_result_Q102H)
    `FROG_ASSERT(exe_branch_target_aligned, clk, rst, branch_target_Q102H[1:0] == 2'b00)

endmodule
