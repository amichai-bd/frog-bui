// RV CPU integration shell
//----------------------------------------------------------
// 1. Connect fetch, control, decode/register-read, execute, memory, writeback.
// 2. Publish the IMEM and data-memory requests to the memory subsystem.
// 3. Publish the committed Q104H retire record for DV observation.
//----------------------------------------------------------
// `rv_ctrl` owns every valid/stall/flush/redirect/commit decision and `rv_ma`
// owns the Q103H-to-Q104H boundary. This shell only wires stages together.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_cpu
(
    input  logic                 clk,
    input  logic                 rst,

    input  logic                 debug_halt_req,
    input  logic                 debug_pc_rst,
    output logic                 debug_halt_ack,

    input  logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,
    input  logic [rv_pkg::RV_XLEN-1:0]   dmem_rd_data_Q104H,

    output logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H,
    output logic                 imem_rd_en_Q100H,
    output rv_pkg::t_core2mem_req        core2dmem_req_Q103H,
    output logic                 core2dmem_req_valid_Q103H,
    output logic                 core2dmem_ready_Q103H,
    output rv_pkg::t_retire              retire_Q104H,
    output logic                 retire_valid_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    rv_pkg::t_if_ctrl      if_ctrl;
    rv_pkg::t_dec_ctrl     dec_ctrl_Q101H;
    rv_pkg::t_exe_ctrl     exe_ctrl_Q102H;
    rv_pkg::t_ma_ctrl      ma_ctrl_Q103H;
    rv_pkg::t_wb_ctrl      wb_ctrl_Q104H;
    rv_pkg::t_wb2rf_req    wb2rf_req_Q104H;
    rv_pkg::t_csr_req      csr_req_Q102H;
    rv_pkg::t_csr_trap_req csr_trap_req_Q102H;
    rv_pkg::t_csr_resp     csr_resp_Q102H;
    rv_pkg::t_csr_trace    csr_trace_Q103H;
    rv_pkg::t_csr_trace    csr_trace_Q104H;

    logic ctrl_valid_Q101H;
    logic ready_Q101H;

    logic [rv_pkg::RV_ADDR_W-1:0] pc_Q101H;
    logic [rv_pkg::RV_ADDR_W-1:0] pc_Q102H;
    logic [rv_pkg::RV_ADDR_W-1:0] pc_Q103H;
    logic [rv_pkg::RV_ADDR_W-1:0] pc_Q104H;

    logic [rv_pkg::RV_INSN_W-1:0] instruction_Q101H;
    logic [rv_pkg::RV_INSN_W-1:0] instruction_Q102H;
    logic [rv_pkg::RV_INSN_W-1:0] instruction_Q103H;
    logic [rv_pkg::RV_INSN_W-1:0] instruction_Q104H;
    logic                 instruction_valid_Q101H;

    logic [rv_pkg::RV_XLEN-1:0] rs1_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] rs2_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] imm_Q102H;

    logic                 branch_cond_met_Q102H;
    logic [rv_pkg::RV_ADDR_W-1:0] branch_target_Q102H;

    logic [rv_pkg::RV_ADDR_W-1:0] pc_plus4_Q103H;
    logic [rv_pkg::RV_XLEN-1:0]   alu_out_Q103H;

    logic [rv_pkg::RV_XLEN-1:0] csr_wr_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] csr_rd_data_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] dmem_wr_data_Q103H;

    logic [rv_pkg::RV_XLEN-1:0] wb_data_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] pre_wb_data_Q104H;
    rv_pkg::t_core2mem_req      core2dmem_req_Q104H;
    logic               core2dmem_req_valid_Q104H;

    //----------------------------------------------------------
    // Memory-stage handshake
    //----------------------------------------------------------

    // A load consumes its response in Q104H, so a held memory stage must hold
    // the memory subsystem's response with it.
    assign core2dmem_ready_Q103H = ma_ctrl_Q103H.ready_Q103H;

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
        .csr_resp_Q102H           (csr_resp_Q102H),
        .dec_ctrl_Q101H           (dec_ctrl_Q101H),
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
        .ctrl               (dec_ctrl_Q101H),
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
    // Execute and CSR stages
    //----------------------------------------------------------

    // Both forwarding sources are the selected writeback value for their stage,
    // so a load or CSR result forwards without an extra path.
    rv_exe u_rv_exe (
        .clk                    (clk),
        .rst                    (rst),
        .ctrl                   (exe_ctrl_Q102H),
        .pc_Q102H               (pc_Q102H),
        .rs1_data_Q102H         (rs1_data_Q102H),
        .rs2_data_Q102H         (rs2_data_Q102H),
        .imm_Q102H              (imm_Q102H),
        .instruction_Q102H      (instruction_Q102H),
        .wb_data_Q103H          (wb_data_Q103H),
        .wb_data_Q104H          (wb2rf_req_Q104H.wb_data_Q104H),
        .csr_resp_Q102H         (csr_resp_Q102H),
        .branch_cond_met_Q102H  (branch_cond_met_Q102H),
        .branch_target_Q102H    (branch_target_Q102H),
        .pc_Q103H               (pc_Q103H),
        .instruction_Q103H      (instruction_Q103H),
        .pc_plus4_Q103H         (pc_plus4_Q103H),
        .alu_out_Q103H          (alu_out_Q103H),
        .csr_req_Q102H          (csr_req_Q102H),
        .csr_trap_req_Q102H     (csr_trap_req_Q102H),
        .csr_wr_data_Q102H      (csr_wr_data_Q102H),
        .csr_trace_Q103H        (csr_trace_Q103H),
        .csr_rd_data_Q103H      (csr_rd_data_Q103H),
        .dmem_wr_data_Q103H     (dmem_wr_data_Q103H)
    );

    rv_csr u_rv_csr (
        .clk                    (clk),
        .rst                    (rst),
        .csr_req_Q102H          (csr_req_Q102H),
        .csr_req_valid_Q102H    (exe_ctrl_Q102H.valid_Q102H &&
                                 exe_ctrl_Q102H.csr_en_Q102H &&
                                 !exe_ctrl_Q102H.load_use_stall_Q102H &&
                                 exe_ctrl_Q102H.ready_Q102H),
        .csr_trap_req_Q102H     (csr_trap_req_Q102H),
        .retire_Q104H           (retire_Q104H),
        .retire_valid_Q104H     (retire_valid_Q104H),
        .csr_resp_Q102H         (csr_resp_Q102H)
    );

    //----------------------------------------------------------
    // Memory-access stage
    //----------------------------------------------------------

    rv_ma u_rv_ma (
        .clk                        (clk),
        .rst                        (rst),
        .ctrl                       (ma_ctrl_Q103H),
        .pc_Q103H                   (pc_Q103H),
        .instruction_Q103H          (instruction_Q103H),
        .pc_plus4_Q103H             (pc_plus4_Q103H),
        .alu_out_Q103H              (alu_out_Q103H),
        .csr_trace_Q103H            (csr_trace_Q103H),
        .csr_rd_data_Q103H          (csr_rd_data_Q103H),
        .dmem_wr_data_Q103H         (dmem_wr_data_Q103H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .wb_data_Q103H              (wb_data_Q103H),
        .pc_Q104H                   (pc_Q104H),
        .instruction_Q104H          (instruction_Q104H),
        .pre_wb_data_Q104H          (pre_wb_data_Q104H),
        .csr_trace_Q104H            (csr_trace_Q104H),
        .core2dmem_req_Q104H        (core2dmem_req_Q104H),
        .core2dmem_req_valid_Q104H  (core2dmem_req_valid_Q104H)
    );

    //----------------------------------------------------------
    // Writeback stage
    //----------------------------------------------------------

    rv_wb u_rv_wb (
        .clk                        (clk),
        .rst                        (rst),
        .ctrl                       (wb_ctrl_Q104H),
        .pc_Q104H                   (pc_Q104H),
        .instruction_Q104H          (instruction_Q104H),
        .pre_wb_data_Q104H          (pre_wb_data_Q104H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .csr_trace_Q104H            (csr_trace_Q104H),
        .core2dmem_req_Q104H        (core2dmem_req_Q104H),
        .core2dmem_req_valid_Q104H  (core2dmem_req_valid_Q104H),
        .wb2rf_req_Q104H            (wb2rf_req_Q104H),
        .retire_Q104H               (retire_Q104H),
        .retire_valid_Q104H         (retire_valid_Q104H)
    );

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(cpu_retire_valid_known, clk, rst, retire_valid_Q104H)
    `FROG_ASSERT_NEVER(cpu_no_retire_while_debug_halted, clk, rst,
                       debug_halt_ack && retire_valid_Q104H)

endmodule
