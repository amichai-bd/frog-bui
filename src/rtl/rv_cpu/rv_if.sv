// Instruction fetch (Q100H stage)
//----------------------------------------------------------
// 1. Send the PC (program counter) to I_MEM (instruction memory).
// 2. Calculate PC+4 and the next PC for sequential fetch or branch redirect.
// 3. Present the fetched instruction and PC to decode (Q101H).
//----------------------------------------------------------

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

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    localparam logic [RV_ADDR_W-1:0] PC_INCREMENT =
        {{(RV_ADDR_W-3){1'b0}}, 3'b100};

    logic [RV_ADDR_W-1:0] pc_Q100H;
    logic [RV_ADDR_W-1:0] pc_plus4_Q100H;
    logic [RV_ADDR_W-1:0] selected_next_pc_Q100H;
    logic [RV_ADDR_W-1:0] next_pc_Q100H;
    logic                 valid_Q100H;
    logic                 next_valid_Q100H;

    //----------------------------------------------------------
    // Main combinational logic
    //----------------------------------------------------------

    // Compute pc_plus4 = current PC + 4 for instruction indexing.
    assign pc_plus4_Q100H = pc_Q100H + PC_INCREMENT;

    // Mux to choose between PC+4 and the execute-stage branch target.
    assign selected_next_pc_Q100H = ctrl.sel_next_pc_alu_out_Q102H ? branch_target_Q102H :
                                                                       pc_plus4_Q100H;

    // Debug PC reset has priority; otherwise a held fetch keeps its current PC.
    assign next_pc_Q100H = debug_pc_rst     ? RV_RESET_PC :
                           ctrl.ready_Q100H ? selected_next_pc_Q100H :
                                              pc_Q100H;

    // The first valid fetch appears after reset/debug reset and a ready cycle.
    assign next_valid_Q100H = debug_pc_rst     ? 1'b0 :
                              ctrl.ready_Q100H ? 1'b1 :
                                                 valid_Q100H;

    // The memory interface uses word addresses while the PC is byte addressed.
    assign imem_word_addr_Q100H = pc_Q100H >> 2;
    assign imem_rd_en_Q100H    = ctrl.ready_Q100H;

    // Pass the instruction response and its PC to the decode boundary.
    assign instruction_Q101H       = imem_instruction_Q101H;
    assign pc_Q101H                = pc_Q100H;
    assign instruction_valid_Q101H = valid_Q100H && ctrl.ready_Q101H;

    // Early visibility for later redirect logic; issue #13 owns final policy.
    assign branch_target_already_fetching_Q102H =
        ctrl.sel_next_pc_alu_out_Q102H && (branch_target_Q102H == pc_Q100H);

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_RST_VAL(pc_Q100H, next_pc_Q100H, clk, rst, RV_RESET_PC)
    `DFF_RST(valid_Q100H, next_valid_Q100H, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(fetch_pc_aligned, clk, rst, pc_Q100H[1:0] == 2'b00)
    `FROG_ASSERT_KNOWN(fetch_instruction_valid_known, clk, rst, instruction_valid_Q101H)
    `FROG_ASSERT_STABLE_WHEN(fetch_pc_stable_when_held, clk, rst,
                             !ctrl.ready_Q100H, pc_Q100H)

endmodule
