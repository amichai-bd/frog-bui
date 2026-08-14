// Instruction fetch (Q100H stage)
//----------------------------------------------------------
// 1. Send the PC (program counter) to I_MEM (instruction memory).
// 2. Calculate PC+4 and the next PC for sequential fetch or branch redirect.
// 3. Present the fetched instruction and PC to decode (Q101H).
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_if
(
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 debug_pc_rst,
    input  rv_pkg::t_if_ctrl             ctrl,
    input  logic [rv_pkg::RV_ADDR_W-1:0] branch_target_Q102H,
    input  logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,

    output logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H,
    output logic                 imem_rd_en_Q100H,
    output logic [rv_pkg::RV_INSN_W-1:0] instruction_Q101H,
    output logic [rv_pkg::RV_ADDR_W-1:0] pc_Q101H,
    output logic                 instruction_valid_Q101H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    localparam logic [rv_pkg::RV_ADDR_W-1:0] PC_INCREMENT =
        {{(rv_pkg::RV_ADDR_W-3){1'b0}}, 3'b100};

    logic [rv_pkg::RV_ADDR_W-1:0] pc_Q100H;
    logic [rv_pkg::RV_ADDR_W-1:0] pc_plus4_Q100H;
    logic [rv_pkg::RV_ADDR_W-1:0] selected_next_pc_Q100H;
    logic [rv_pkg::RV_ADDR_W-1:0] next_pc_Q100H;
    logic                 valid_Q100H;
    logic                 next_valid_Q100H;
    logic                 fetch_advance_Q100H;

    //----------------------------------------------------------
    // Main combinational logic
    //----------------------------------------------------------

    // Compute pc_plus4 = current PC + 4 for instruction indexing.
    assign pc_plus4_Q100H = pc_Q100H + PC_INCREMENT;

    // Mux to choose between pc_plus4 and branch_target
    assign selected_next_pc_Q100H = ctrl.trap_redirect_Q102H
        ? ctrl.redirect_pc_Q102H : ctrl.sel_next_pc_branch_target_Q102H
            ? branch_target_Q102H : pc_plus4_Q100H;

    // Hold the PC until the first fetch is valid, otherwise the instruction at
    // RV_RESET_PC is issued as invalid and never retires
    assign fetch_advance_Q100H = valid_Q100H && ctrl.ready_Q100H;

    // Mux for the next PC: debug reset, advance, or hold
    assign next_pc_Q100H = debug_pc_rst        ? rv_pkg::RV_RESET_PC :
                           fetch_advance_Q100H ? selected_next_pc_Q100H :
                                                 pc_Q100H;

    // Fetch becomes valid one cycle after reset or debug reset
    assign next_valid_Q100H = debug_pc_rst     ? 1'b0 :
                              ctrl.ready_Q100H ? 1'b1 :
                                                 valid_Q100H;

    // I_MEM is word addressed, the PC is byte addressed
    assign imem_word_addr_Q100H = pc_Q100H >> 2;
    assign imem_rd_en_Q100H     = ctrl.ready_Q100H;

    // Decode boundary: I_MEM read is combinational, so Q100H and Q101H share a cycle
    assign instruction_Q101H       = imem_instruction_Q101H;
    assign pc_Q101H                = pc_Q100H;
    assign instruction_valid_Q101H = valid_Q100H && ctrl.ready_Q101H;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_RST_VAL(pc_Q100H, next_pc_Q100H, clk, rst, rv_pkg::RV_RESET_PC)
    `DFF_RST(valid_Q100H, next_valid_Q100H, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(fetch_pc_aligned, clk, rst, pc_Q100H[1:0] == 2'b00)
    `FROG_ASSERT_KNOWN(fetch_instruction_valid_known, clk, rst, instruction_valid_Q101H)
    `FROG_ASSERT_STABLE_WHEN(fetch_pc_stable_when_held, clk, rst,
                             !ctrl.ready_Q100H, pc_Q100H)

endmodule
