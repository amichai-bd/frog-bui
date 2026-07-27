// FROG RV CPU baseline fetch stage.
// Owns reset PC, sequential PC+4 fetch, and decode-stage instruction payload.

`include "../common/macros.svh"

module rv_if
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 debug_pc_rst,
    input  t_if_ctrl             ctrl,
    input  logic [RV_ADDR_W-1:0] branch_target_Q102H,
    input  logic [RV_INSN_W-1:0] imem_instruction_Q101H,

    output logic [RV_ADDR_W-1:0] imem_word_addr_Q100H,
    output logic                 imem_rd_en_Q100H,
    output logic [RV_INSN_W-1:0] instruction_Q101H,
    output logic [RV_ADDR_W-1:0] pc_Q101H,
    output logic                 instruction_valid_Q101H,
    output logic                 branch_target_already_fetching_Q102H
);

    logic [RV_ADDR_W-1:0] pc_Q100H;
    logic [RV_ADDR_W-1:0] pc_D100H;
    logic                 valid_Q100H;
    logic                 valid_D100H;

    always_comb begin
        pc_D100H = pc_Q100H;
        valid_D100H = valid_Q100H;

        if (debug_pc_rst) begin
            pc_D100H = RV_RESET_PC;
            valid_D100H = 1'b0;
        end else if (ctrl.ready_Q100H) begin
            pc_D100H = ctrl.sel_next_pc_alu_out_Q102H
                ? branch_target_Q102H
                : pc_Q100H + {{(RV_ADDR_W-3){1'b0}}, 3'b100};
            valid_D100H = 1'b1;
        end
    end

    `DFF_RST_VAL(pc_Q100H, pc_D100H, clk, rst, RV_RESET_PC)
    `DFF_RST(valid_Q100H, valid_D100H, clk, rst)

    assign imem_word_addr_Q100H = {2'b00, pc_Q100H[RV_ADDR_W-1:2]};
    assign imem_rd_en_Q100H = ctrl.ready_Q100H;
    assign instruction_Q101H = imem_instruction_Q101H;
    assign pc_Q101H = pc_Q100H;
    assign instruction_valid_Q101H = valid_Q100H && ctrl.ready_Q101H;
    assign branch_target_already_fetching_Q102H =
        ctrl.sel_next_pc_alu_out_Q102H && (branch_target_Q102H == pc_Q100H);

    `FROG_ASSERT(fetch_pc_aligned, clk, rst, pc_Q100H[1:0] == 2'b00)
    `FROG_ASSERT_KNOWN(fetch_instruction_valid_known, clk, rst, instruction_valid_Q101H)
    `FROG_ASSERT_STABLE_WHEN(fetch_pc_stable_when_held, clk, rst,
                             !ctrl.ready_Q100H, pc_Q100H)

endmodule
