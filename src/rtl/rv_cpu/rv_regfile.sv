// FROG RV CPU register file baseline.
// Owns x0 suppression and two-read/one-write register storage.

`include "../common/macros.svh"

module rv_regfile
    import rv_pkg::*;
(
    input  logic                    clk,
    input  logic                    rst,

    input  logic [RV_REG_IDX_W-1:0] rs1_addr_Q101H,
    input  logic [RV_REG_IDX_W-1:0] rs2_addr_Q101H,

    input  t_wb2rf_req              wb2rf_req_Q104H,

    output logic [RV_XLEN-1:0]      rs1_data_Q101H,
    output logic [RV_XLEN-1:0]      rs2_data_Q101H
);

    logic [RV_XLEN-1:0] regs_Q[RV_REG_COUNT];
    logic [RV_XLEN-1:0] regs_D[RV_REG_COUNT];

    always_comb begin
        for (int i = 0; i < RV_REG_COUNT; i++) begin
            regs_D[i] = regs_Q[i];
        end

        regs_D[RV_REG_ZERO] = '0;
        if (wb2rf_req_Q104H.reg_write_en_Q104H &&
            (wb2rf_req_Q104H.reg_dst_Q104H != RV_REG_ZERO)) begin
            regs_D[wb2rf_req_Q104H.reg_dst_Q104H] = wb2rf_req_Q104H.data_Q104H;
        end
    end

    `DFF_MEM_RST(regs_Q, regs_D, clk, rst, 1'b1)

    assign rs1_data_Q101H =
        (rs1_addr_Q101H == RV_REG_ZERO) ? '0 : regs_Q[rs1_addr_Q101H];
    assign rs2_data_Q101H =
        (rs2_addr_Q101H == RV_REG_ZERO) ? '0 : regs_Q[rs2_addr_Q101H];

    `FROG_ASSERT_KNOWN(regfile_rs1_addr_known, clk, rst, rs1_addr_Q101H)
    `FROG_ASSERT_KNOWN(regfile_rs2_addr_known, clk, rst, rs2_addr_Q101H)
    `FROG_ASSERT(regfile_x0_zero, clk, rst, regs_Q[RV_REG_ZERO] == '0)

endmodule
