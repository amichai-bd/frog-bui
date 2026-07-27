// Decode and register-read stage (Q101H to Q102H)
//----------------------------------------------------------
// 1. Read source operands from the register file.
// 2. Build the immediate value selected by decode control.
// 3. Register decode payloads into the execute stage.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_dec
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,
    input  t_decode_ctrl         ctrl,
    input  logic [RV_ADDR_W-1:0] pc_Q101H,
    input  logic [RV_INSN_W-1:0] instruction_Q101H,
    input  t_wb2rf_req           wb2rf_req_Q104H,

    output logic [RV_ADDR_W-1:0] pc_Q102H,
    output logic [RV_INSN_W-1:0] instruction_Q102H,
    output logic [RV_XLEN-1:0]   reg_data1_Q102H,
    output logic [RV_XLEN-1:0]   reg_data2_Q102H,
    output logic [RV_XLEN-1:0]   imm_Q102H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [RV_XLEN-1:0] reg_data1_Q101H;
    logic [RV_XLEN-1:0] reg_data2_Q101H;
    logic [RV_XLEN-1:0] imm_Q101H;

    //----------------------------------------------------------
    // Immediate generator
    //----------------------------------------------------------

    function automatic logic [RV_XLEN-1:0] build_immediate_Q101H(
        input t_imm_sel                imm_sel,
        input logic [RV_INSN_W-1:0]    instruction
    );
        unique case (imm_sel)
            IMM_I_TYPE: build_immediate_Q101H = {{20{instruction[31]}},
                                                 instruction[31:20]};
            IMM_S_TYPE: build_immediate_Q101H = {{20{instruction[31]}},
                                                 instruction[31:25],
                                                 instruction[11:7]};
            IMM_B_TYPE: build_immediate_Q101H = {{19{instruction[31]}},
                                                 instruction[31],
                                                 instruction[7],
                                                 instruction[30:25],
                                                 instruction[11:8],
                                                 1'b0};
            IMM_U_TYPE: build_immediate_Q101H = {instruction[31:12], 12'b0};
            IMM_J_TYPE: build_immediate_Q101H = {{11{instruction[31]}},
                                                 instruction[31],
                                                 instruction[19:12],
                                                 instruction[20],
                                                 instruction[30:21],
                                                 1'b0};
            default:    build_immediate_Q101H = '0;
        endcase
    endfunction

    // Keep the immediate calculation named and visible at the decode boundary.
    assign imm_Q101H = build_immediate_Q101H(ctrl.imm_sel, instruction_Q101H);

    //----------------------------------------------------------
    // Register file read/write
    //----------------------------------------------------------

    rv_regfile u_regfile (
        .clk              (clk),
        .rst              (rst),
        .rs1_addr_Q101H   (ctrl.rs1),
        .rs2_addr_Q101H   (ctrl.rs2),
        .wb2rf_req_Q104H  (wb2rf_req_Q104H),
        .rs1_data_Q101H   (reg_data1_Q101H),
        .rs2_data_Q101H   (reg_data2_Q101H)
    );

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_RST(pc_Q102H, pc_Q101H, clk, rst)
    `DFF_RST(instruction_Q102H, instruction_Q101H, clk, rst)
    `DFF_RST(reg_data1_Q102H, reg_data1_Q101H, clk, rst)
    `DFF_RST(reg_data2_Q102H, reg_data2_Q101H, clk, rst)
    `DFF_RST(imm_Q102H, imm_Q101H, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(decode_instruction_known, clk, rst, instruction_Q101H)
    `FROG_ASSERT_KNOWN(decode_imm_known, clk, rst, imm_Q101H)

endmodule
