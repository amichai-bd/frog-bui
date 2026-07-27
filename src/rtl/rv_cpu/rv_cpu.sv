// RV CPU baseline integration shell
//----------------------------------------------------------
// 1. Connect fetch, control-decode, decode/register-read, and execute.
// 2. Hold fetch and retire while debug halt is requested.
// 3. Provide an early Q104H retire hook for DV observation.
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
    t_decode_ctrl ctrl_Q101H;
    t_exe_ctrl    next_exe_ctrl_Q102H;
    t_exe_ctrl    exe_ctrl_Q102H;
    t_wb2rf_req   wb2rf_req_Q104H;
    t_csr_resp    csr_resp_Q102H;

    logic ctrl_valid_Q101H;
    logic ctrl_valid_Q102H;
    logic ctrl_valid_Q103H;
    logic ctrl_valid_Q104H;

    logic [RV_ADDR_W-1:0] pc_Q101H;
    logic [RV_ADDR_W-1:0] pc_Q102H;
    logic [RV_ADDR_W-1:0] pc_Q103H;
    logic [RV_ADDR_W-1:0] pc_Q104H;

    logic [RV_INSN_W-1:0] instruction_Q101H;
    logic [RV_INSN_W-1:0] instruction_Q102H;
    logic [RV_INSN_W-1:0] instruction_Q103H;
    logic [RV_INSN_W-1:0] instruction_Q104H;
    logic                 instruction_valid_Q101H;

    logic [RV_XLEN-1:0] reg_data1_Q102H;
    logic [RV_XLEN-1:0] reg_data2_Q102H;
    logic [RV_XLEN-1:0] imm_Q102H;

    logic                 branch_cond_met_Q102H;
    logic [RV_ADDR_W-1:0] branch_target_Q102H;
    logic                 branch_target_already_fetching_Q102H;

    logic [RV_ADDR_W-1:0] pc_plus4_Q103H;
    logic [RV_XLEN-1:0]   alu_out_Q103H;
    logic [RV_XLEN-1:0]   alu_out_Q104H;
    logic                 reg_write_en_Q103H;
    logic                 reg_write_en_Q104H;
    logic [RV_REG_IDX_W-1:0] reg_dst_Q103H;
    logic [RV_REG_IDX_W-1:0] reg_dst_Q104H;

    logic [RV_XLEN-1:0] csr_wr_data_Q102H;
    logic [RV_XLEN-1:0] csr_rd_data_Q103H;
    logic [RV_XLEN-1:0] dmem_wr_data_Q103H;

    //----------------------------------------------------------
    // Debug and deferred subsystem defaults
    //----------------------------------------------------------

    // Debug halt is a simple hold/ack in the baseline; issue #13 owns policy.
    assign debug_halt_ack = debug_halt_req;

    assign if_ctrl.ready_Q100H                = !debug_halt_req;
    assign if_ctrl.ready_Q101H                = !debug_halt_req;
    assign if_ctrl.sel_next_pc_alu_out_Q102H  = 1'b0;

    // CSR and data memory paths are intentionally inactive until later issues.
    assign csr_resp_Q102H              = '0;
    assign core2dmem_req_Q103H         = '0;
    assign core2dmem_req_valid_Q103H   = 1'b0;

    //----------------------------------------------------------
    // Fetch and decode stages
    //----------------------------------------------------------

    rv_if u_rv_if (
        .clk                                   (clk),
        .rst                                   (rst),
        .debug_pc_rst                          (debug_pc_rst),
        .ctrl                                  (if_ctrl),
        .branch_target_Q102H                   (branch_target_Q102H),
        .imem_instruction_Q101H                (imem_instruction_Q101H),
        .imem_word_addr_Q100H                  (imem_word_addr_Q100H),
        .imem_rd_en_Q100H                      (imem_rd_en_Q100H),
        .instruction_Q101H                     (instruction_Q101H),
        .pc_Q101H                              (pc_Q101H),
        .instruction_valid_Q101H               (instruction_valid_Q101H),
        .branch_target_already_fetching_Q102H  (branch_target_already_fetching_Q102H)
    );

    rv_ctrl_decode u_rv_ctrl_decode (
        .instruction_valid_Q101H  (instruction_valid_Q101H),
        .instruction_Q101H        (instruction_Q101H),
        .ctrl_Q101H               (ctrl_Q101H),
        .ctrl_valid_Q101H         (ctrl_valid_Q101H)
    );

    rv_decode u_rv_decode (
        .clk                (clk),
        .rst                (rst),
        .ctrl               (ctrl_Q101H),
        .pc_Q101H           (pc_Q101H),
        .instruction_Q101H  (instruction_Q101H),
        .wb2rf_req_Q104H    (wb2rf_req_Q104H),
        .pc_Q102H           (pc_Q102H),
        .instruction_Q102H  (instruction_Q102H),
        .reg_data1_Q102H    (reg_data1_Q102H),
        .reg_data2_Q102H    (reg_data2_Q102H),
        .imm_Q102H          (imm_Q102H)
    );

    //----------------------------------------------------------
    // Decode-to-execute control transition
    //----------------------------------------------------------

    // Expand the decode control record into the execute-stage shape.
    assign next_exe_ctrl_Q102H.reg_src1_Q102H            = ctrl_Q101H.rs1;
    assign next_exe_ctrl_Q102H.reg_src2_Q102H            = ctrl_Q101H.rs2;
    assign next_exe_ctrl_Q102H.reg_dst_Q103H             = ctrl_Q101H.rd;
    assign next_exe_ctrl_Q102H.reg_dst_Q104H             = ctrl_Q101H.rd;
    assign next_exe_ctrl_Q102H.reg_write_en_Q103H        = ctrl_Q101H.reg_write_en;
    assign next_exe_ctrl_Q102H.reg_write_en_Q104H        = ctrl_Q101H.reg_write_en;
    assign next_exe_ctrl_Q102H.sel_alu_in1_Q102H         = ctrl_Q101H.sel_alu_in1;
    assign next_exe_ctrl_Q102H.sel_alu_in2_Q102H         = ctrl_Q101H.sel_alu_in2;
    assign next_exe_ctrl_Q102H.alu_op_Q102H              = ctrl_Q101H.alu_op;
    assign next_exe_ctrl_Q102H.branch_kind_Q102H         = ctrl_Q101H.branch_kind;
    assign next_exe_ctrl_Q102H.is_jalr_Q102H             = ctrl_Q101H.pc_sel == PC_SEL_JUMP;
    assign next_exe_ctrl_Q102H.csr_en_Q102H              = ctrl_Q101H.csr_en;
    assign next_exe_ctrl_Q102H.csr_op_Q102H              = ctrl_Q101H.csr_op;
    assign next_exe_ctrl_Q102H.csr_addr_Q102H            = ctrl_Q101H.csr_addr;
    assign next_exe_ctrl_Q102H.csr_imm_en_Q102H          = ctrl_Q101H.csr_imm_en;
    assign next_exe_ctrl_Q102H.csr_imm_Q102H             = ctrl_Q101H.csr_imm;
    assign next_exe_ctrl_Q102H.illegal_instruction_Q102H = ctrl_Q101H.illegal_instruction;
    assign next_exe_ctrl_Q102H.is_mret_Q102H             = ctrl_Q101H.is_mret;

    `DFF_RST(exe_ctrl_Q102H, next_exe_ctrl_Q102H, clk, rst)
    `DFF_RST(ctrl_valid_Q102H, ctrl_valid_Q101H, clk, rst)

    //----------------------------------------------------------
    // Execute stage
    //----------------------------------------------------------

    rv_exe u_rv_exe (
        .clk                       (clk),
        .rst                       (rst),
        .ctrl                      (exe_ctrl_Q102H),
        .pc_Q102H                  (pc_Q102H),
        .reg_data1_Q102H           (reg_data1_Q102H),
        .reg_data2_Q102H           (reg_data2_Q102H),
        .imm_Q102H                 (imm_Q102H),
        .instruction_Q102H         (instruction_Q102H),
        .wb_data_Q103H             (alu_out_Q103H),
        .wb_data_Q104H             (alu_out_Q104H),
        .csr_resp_Q102H            (csr_resp_Q102H),
        .branch_cond_met_Q102H     (branch_cond_met_Q102H),
        .branch_target_Q102H       (branch_target_Q102H),
        .pc_Q103H                  (pc_Q103H),
        .instruction_Q103H         (instruction_Q103H),
        .pc_plus4_Q103H            (pc_plus4_Q103H),
        .alu_out_Q103H             (alu_out_Q103H),
        .csr_wr_data_Q102H         (csr_wr_data_Q102H),
        .csr_rd_data_Q103H         (csr_rd_data_Q103H),
        .dmem_wr_data_Q103H        (dmem_wr_data_Q103H)
    );

    //----------------------------------------------------------
    // Writeback and retire pipeline
    //----------------------------------------------------------

    // Delay valid, destination, and data together so Q104H writeback is aligned.
    `DFF_RST(ctrl_valid_Q103H, ctrl_valid_Q102H, clk, rst)
    `DFF_RST(ctrl_valid_Q104H, ctrl_valid_Q103H, clk, rst)
    `DFF_RST(pc_Q104H, pc_Q103H, clk, rst)
    `DFF_RST(instruction_Q104H, instruction_Q103H, clk, rst)
    `DFF_RST(alu_out_Q104H, alu_out_Q103H, clk, rst)
    `DFF_RST(reg_write_en_Q103H, exe_ctrl_Q102H.reg_write_en_Q103H, clk, rst)
    `DFF_RST(reg_write_en_Q104H, reg_write_en_Q103H, clk, rst)
    `DFF_RST(reg_dst_Q103H, exe_ctrl_Q102H.reg_dst_Q103H, clk, rst)
    `DFF_RST(reg_dst_Q104H, reg_dst_Q103H, clk, rst)

    assign wb2rf_req_Q104H.reg_write_en_Q104H =
        ctrl_valid_Q104H && reg_write_en_Q104H && !debug_halt_req;
    assign wb2rf_req_Q104H.reg_dst_Q104H = reg_dst_Q104H;
    assign wb2rf_req_Q104H.wb_data_Q104H = alu_out_Q104H;

    //----------------------------------------------------------
    // Retire trace construction
    //----------------------------------------------------------

    // Memory and trap fields are zeroed until their owning follow-up issues land.
    assign retire_Q104H.pc          = pc_Q104H;
    assign retire_Q104H.instruction = instruction_Q104H;
    assign retire_Q104H.rf_write_en = wb2rf_req_Q104H.reg_write_en_Q104H;
    assign retire_Q104H.rf_rd       = wb2rf_req_Q104H.reg_dst_Q104H;
    assign retire_Q104H.rf_data     = wb2rf_req_Q104H.wb_data_Q104H;
    assign retire_Q104H.mem_valid   = 1'b0;
    assign retire_Q104H.mem_write   = 1'b0;
    assign retire_Q104H.mem_addr    = '0;
    assign retire_Q104H.mem_wdata   = '0;
    assign retire_Q104H.mem_rdata   = dmem_rd_data_Q104H;
    assign retire_Q104H.mem_byte_en = '0;
    assign retire_Q104H.trap        = 1'b0;
    assign retire_Q104H.trap_cause  = '0;

    assign retire_valid_Q104H = ctrl_valid_Q104H && !debug_halt_req;

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(cpu_retire_valid_known, clk, rst, retire_valid_Q104H)
    `FROG_ASSERT_NEVER(cpu_no_retire_during_debug, clk, rst,
                       debug_halt_req && retire_valid_Q104H)

endmodule
