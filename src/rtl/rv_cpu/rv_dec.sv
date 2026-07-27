// FROG RV CPU baseline decode/register-read stage.
// Owns immediate construction, register read addresses, and Q102 payload flops.

`include "../common/macros.svh"

module rv_dec
    import rv_pkg::*;
(
    input  logic                clk,
    input  logic                rst,
    input  t_decode_ctrl        ctrl,
    input  logic [RV_ADDR_W-1:0] pc_Q101H,
    input  logic [RV_INSN_W-1:0] instruction_Q101H,
    input  t_wb2rf_req          wb2rf_req_Q104H,

    output logic [RV_ADDR_W-1:0] pc_Q102H,
    output logic [RV_INSN_W-1:0] instruction_Q102H,
    output logic [RV_XLEN-1:0]  reg_data1_Q102H,
    output logic [RV_XLEN-1:0]  reg_data2_Q102H,
    output logic [RV_XLEN-1:0]  imm_Q102H
);

    logic [RV_XLEN-1:0] reg_data1_Q101H;
    logic [RV_XLEN-1:0] reg_data2_Q101H;
    logic [RV_XLEN-1:0] imm_Q101H;

    rv_regfile u_regfile (
        .clk(clk),
        .rst(rst),
        .rs1_addr_Q101H(ctrl.rs1),
        .rs2_addr_Q101H(ctrl.rs2),
        .wb2rf_req_Q104H(wb2rf_req_Q104H),
        .rs1_data_Q101H(reg_data1_Q101H),
        .rs2_data_Q101H(reg_data2_Q101H)
    );

    always_comb begin
        unique case (ctrl.imm_sel)
            IMM_I_TYPE: imm_Q101H = {{20{instruction_Q101H[31]}},
                                     instruction_Q101H[31:20]};
            IMM_S_TYPE: imm_Q101H = {{20{instruction_Q101H[31]}},
                                     instruction_Q101H[31:25],
                                     instruction_Q101H[11:7]};
            IMM_B_TYPE: imm_Q101H = {{19{instruction_Q101H[31]}},
                                     instruction_Q101H[31],
                                     instruction_Q101H[7],
                                     instruction_Q101H[30:25],
                                     instruction_Q101H[11:8],
                                     1'b0};
            IMM_U_TYPE: imm_Q101H = {instruction_Q101H[31:12], 12'b0};
            IMM_J_TYPE: imm_Q101H = {{11{instruction_Q101H[31]}},
                                     instruction_Q101H[31],
                                     instruction_Q101H[19:12],
                                     instruction_Q101H[20],
                                     instruction_Q101H[30:21],
                                     1'b0};
            default:    imm_Q101H = '0;
        endcase
    end

    `DFF_RST(pc_Q102H, pc_Q101H, clk, rst)
    `DFF_RST(instruction_Q102H, instruction_Q101H, clk, rst)
    `DFF_RST(reg_data1_Q102H, reg_data1_Q101H, clk, rst)
    `DFF_RST(reg_data2_Q102H, reg_data2_Q101H, clk, rst)
    `DFF_RST(imm_Q102H, imm_Q101H, clk, rst)

    `FROG_ASSERT_KNOWN(decode_instruction_known, clk, rst, instruction_Q101H)
    `FROG_ASSERT_KNOWN(decode_imm_known, clk, rst, imm_Q101H)

endmodule
