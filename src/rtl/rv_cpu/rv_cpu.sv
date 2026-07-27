// RV CPU integration shell
//----------------------------------------------------------
// 1. Connect fetch, control, decode/register-read, execute, and writeback.
// 2. Carry the Q103H payload into the Q104H writeback boundary.
// 3. Publish the committed Q104H retire record for DV observation.
//----------------------------------------------------------
// `rv_ctrl` owns every valid/stall/flush/redirect/commit decision. This shell
// only wires stages together and stages the datapath payload it owns.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_cpu
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,

    input  logic                 debug_halt_req,
    input  logic                 debug_pc_rst,
    output logic                 debug_halt_ack,

    input  logic [RV_INSN_W-1:0] imem_instruction_Q101H,
    input  logic [RV_XLEN-1:0]   dmem_rd_data_Q104H,

    output logic [RV_ADDR_W-1:0] imem_word_addr_Q100H,
    output logic                 imem_rd_en_Q100H,
    output t_core2mem_req        core2dmem_req_Q103H,
    output logic                 core2dmem_req_valid_Q103H,
    output t_retire              retire_Q104H,
    output logic                 retire_valid_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    t_if_ctrl     if_ctrl;
    t_ctrl        ctrl_Q101H;
    t_exe_ctrl    exe_ctrl_Q102H;
    t_ma_ctrl     ma_ctrl_Q103H;
    t_wb_ctrl     wb_ctrl_Q104H;
    t_wb2rf_req   wb2rf_req_Q104H;
    t_csr_resp    csr_resp_Q102H;

    logic ctrl_valid_Q101H;
    logic ready_Q101H;

    logic [RV_ADDR_W-1:0] pc_Q101H;
    logic [RV_ADDR_W-1:0] pc_Q102H;
    logic [RV_ADDR_W-1:0] pc_Q103H;
    logic [RV_ADDR_W-1:0] pc_Q104H;

    logic [RV_INSN_W-1:0] instruction_Q101H;
    logic [RV_INSN_W-1:0] instruction_Q102H;
    logic [RV_INSN_W-1:0] instruction_Q103H;
    logic [RV_INSN_W-1:0] instruction_Q104H;
    logic                 instruction_valid_Q101H;

    logic [RV_XLEN-1:0] rs1_data_Q102H;
    logic [RV_XLEN-1:0] rs2_data_Q102H;
    logic [RV_XLEN-1:0] imm_Q102H;

    logic                 branch_cond_met_Q102H;
    logic [RV_ADDR_W-1:0] branch_target_Q102H;

    logic [RV_ADDR_W-1:0] pc_plus4_Q103H;
    logic [RV_ADDR_W-1:0] pc_plus4_Q104H;
    logic [RV_XLEN-1:0]   alu_out_Q103H;
    logic [RV_XLEN-1:0]   alu_out_Q104H;

    logic [RV_XLEN-1:0] csr_wr_data_Q102H;
    logic [RV_XLEN-1:0] csr_rd_data_Q103H;
    logic [RV_XLEN-1:0] csr_rd_data_Q104H;
    logic [RV_XLEN-1:0] dmem_wr_data_Q103H;

    //----------------------------------------------------------
    // Deferred subsystem defaults
    //----------------------------------------------------------

    // The CSR block is deferred to a later issue, so its response reads as zero.
    assign csr_resp_Q102H = '0;

    // Control already derives the memory command, but request address, byte-lane,
    // and data construction belong to `rv_ma` and the memory subsystem in issue
    // #14. Until then the request payload stays inactive.
    assign core2dmem_req_Q103H       = '0;
    assign core2dmem_req_valid_Q103H =
        ma_ctrl_Q103H.dmem_rd_en_Q103H || ma_ctrl_Q103H.dmem_wr_en_Q103H;

    //----------------------------------------------------------
    // Fetch, control, and decode stages
    //----------------------------------------------------------

    rv_if u_rv_if (
        .clk                      (clk),
        .rst                      (rst),
        .debug_pc_rst             (debug_pc_rst),
        .ctrl                     (if_ctrl),
        .branch_target_Q102H      (branch_target_Q102H),
        .imem_instruction_Q101H   (imem_instruction_Q101H),
        .imem_word_addr_Q100H     (imem_word_addr_Q100H),
        .imem_rd_en_Q100H         (imem_rd_en_Q100H),
        .instruction_Q101H        (instruction_Q101H),
        .pc_Q101H                 (pc_Q101H),
        .instruction_valid_Q101H  (instruction_valid_Q101H)
    );

    rv_ctrl u_rv_ctrl (
        .clk                      (clk),
        .rst                      (rst),
        .debug_halt_req           (debug_halt_req),
        .instruction_valid_Q101H  (instruction_valid_Q101H),
        .instruction_Q101H        (instruction_Q101H),
        .branch_cond_met_Q102H    (branch_cond_met_Q102H),
        .ctrl_Q101H               (ctrl_Q101H),
        .ctrl_valid_Q101H         (ctrl_valid_Q101H),
        .ready_Q101H              (ready_Q101H),
        .if_ctrl                  (if_ctrl),
        .exe_ctrl_Q102H           (exe_ctrl_Q102H),
        .ma_ctrl_Q103H            (ma_ctrl_Q103H),
        .wb_ctrl_Q104H            (wb_ctrl_Q104H),
        .debug_halt_ack           (debug_halt_ack)
    );

    rv_dec u_rv_dec (
        .clk                (clk),
        .rst                (rst),
        .ctrl               (ctrl_Q101H),
        .ready_Q101H        (ready_Q101H),
        .pc_Q101H           (pc_Q101H),
        .instruction_Q101H  (instruction_Q101H),
        .wb2rf_req_Q104H    (wb2rf_req_Q104H),
        .pc_Q102H           (pc_Q102H),
        .instruction_Q102H  (instruction_Q102H),
        .rs1_data_Q102H     (rs1_data_Q102H),
        .rs2_data_Q102H     (rs2_data_Q102H),
        .imm_Q102H          (imm_Q102H)
    );

    //----------------------------------------------------------
    // Execute stage
    //----------------------------------------------------------

    // Q103H forwards the ALU result directly; Q104H forwards the final selected
    // writeback value so load and CSR results forward correctly once they exist.
    rv_exe u_rv_exe (
        .clk                    (clk),
        .rst                    (rst),
        .ctrl                   (exe_ctrl_Q102H),
        .pc_Q102H               (pc_Q102H),
        .rs1_data_Q102H         (rs1_data_Q102H),
        .rs2_data_Q102H         (rs2_data_Q102H),
        .imm_Q102H              (imm_Q102H),
        .instruction_Q102H      (instruction_Q102H),
        .wb_data_Q103H          (alu_out_Q103H),
        .wb_data_Q104H          (wb2rf_req_Q104H.wb_data_Q104H),
        .csr_resp_Q102H         (csr_resp_Q102H),
        .branch_cond_met_Q102H  (branch_cond_met_Q102H),
        .branch_target_Q102H    (branch_target_Q102H),
        .pc_Q103H               (pc_Q103H),
        .instruction_Q103H      (instruction_Q103H),
        .pc_plus4_Q103H         (pc_plus4_Q103H),
        .alu_out_Q103H          (alu_out_Q103H),
        .csr_wr_data_Q102H      (csr_wr_data_Q102H),
        .csr_rd_data_Q103H      (csr_rd_data_Q103H),
        .dmem_wr_data_Q103H     (dmem_wr_data_Q103H)
    );

    //----------------------------------------------------------
    // Memory-to-writeback payload staging
    //----------------------------------------------------------

    // `rv_ma` owns this boundary from issue #14; until then the shell carries the
    // execute payload across Q103H to Q104H so writeback stays aligned.
    `DFF_RST_EN(pc_Q104H, pc_Q103H, clk, ma_ctrl_Q103H.ready_Q103H, rst, '0)
    `DFF_RST_EN(instruction_Q104H, instruction_Q103H, clk, ma_ctrl_Q103H.ready_Q103H, rst, '0)
    `DFF_RST_EN(pc_plus4_Q104H, pc_plus4_Q103H, clk, ma_ctrl_Q103H.ready_Q103H, rst, '0)
    `DFF_RST_EN(alu_out_Q104H, alu_out_Q103H, clk, ma_ctrl_Q103H.ready_Q103H, rst, '0)
    `DFF_RST_EN(csr_rd_data_Q104H, csr_rd_data_Q103H, clk, ma_ctrl_Q103H.ready_Q103H, rst, '0)

    //----------------------------------------------------------
    // Writeback stage
    //----------------------------------------------------------

    rv_wb u_rv_wb (
        .clk                 (clk),
        .rst                 (rst),
        .ctrl                (wb_ctrl_Q104H),
        .pc_Q104H            (pc_Q104H),
        .instruction_Q104H   (instruction_Q104H),
        .pc_plus4_Q104H      (pc_plus4_Q104H),
        .alu_out_Q104H       (alu_out_Q104H),
        .csr_rd_data_Q104H   (csr_rd_data_Q104H),
        .dmem_rd_data_Q104H  (dmem_rd_data_Q104H),
        .wb2rf_req_Q104H     (wb2rf_req_Q104H),
        .retire_Q104H        (retire_Q104H),
        .retire_valid_Q104H  (retire_valid_Q104H)
    );

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(cpu_retire_valid_known, clk, rst, retire_valid_Q104H)
    `FROG_ASSERT_NEVER(cpu_no_retire_during_debug, clk, rst,
                       debug_halt_req && retire_valid_Q104H)
    `FROG_ASSERT_NEVER(cpu_no_dmem_request_before_issue_14, clk, rst,
                       core2dmem_req_valid_Q103H)

endmodule
