// Control (Q101H decode and Q100H-Q104H pipeline steering)
//----------------------------------------------------------
// 1. Split the instruction into opcode, register, and funct fields.
// 2. Classify the baseline ALU/LUI/AUIPC/branch/jump/load/store instructions.
// 3. Pipeline the control record from Q101H to Q104H.
// 4. Own branch redirect, flush, stall/debug hold, and commit qualification.
//----------------------------------------------------------
// Control owns whether a value is valid, stalled, flushed, or committed.
// Datapath modules own the values themselves.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_ctrl
(
    input  logic                 clk,
    input  logic                 rst,
    input  logic                 debug_halt_req,
    input  logic                 instruction_valid_Q101H,
    input  logic [rv_pkg::RV_INSN_W-1:0] instruction_Q101H,
    input  logic                 branch_cond_met_Q102H,
    input  rv_pkg::t_csr_resp            csr_resp_Q102H,

    output rv_pkg::t_dec_ctrl            dec_ctrl_Q101H,
    output logic                 ctrl_valid_Q101H,
    output logic                 ready_Q101H,
    output rv_pkg::t_if_ctrl             if_ctrl,
    output rv_pkg::t_exe_ctrl            exe_ctrl_Q102H,
    output rv_pkg::t_ma_ctrl             ma_ctrl_Q103H,
    output rv_pkg::t_wb_ctrl             wb_ctrl_Q104H,
    output logic                 debug_halt_ack
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [6:0] opcode_bits_Q101H;
    logic [2:0] funct3_Q101H;
    logic [6:0] funct7_Q101H;

    rv_pkg::t_opcode           opcode_Q101H;
    rv_pkg::t_alu_op           r_type_alu_op_Q101H;
    rv_pkg::t_alu_op           i_type_alu_op_Q101H;
    rv_pkg::t_branch_kind      branch_kind_Q101H;
    rv_pkg::t_mem_access_width mem_width_Q101H;

    logic is_r_type_Q101H;
    logic is_i_type_Q101H;
    logic is_lui_Q101H;
    logic is_auipc_Q101H;
    logic is_branch_Q101H;
    logic is_load_Q101H;
    logic is_store_Q101H;
    logic is_jal_Q101H;
    logic is_jalr_Q101H;
    logic is_jump_Q101H;
    logic is_misc_mem_Q101H;
    logic is_fence_Q101H;
    logic is_fence_i_Q101H;
    logic is_system_Q101H;
    logic is_csr_Q101H;
    logic is_mret_Q101H;
    logic is_alu_class_Q101H;
    logic is_writeback_op_Q101H;
    logic is_pc_relative_op_Q101H;
    logic uses_imm_operand_Q101H;
    logic alu_funct3_supported_Q101H;
    logic r_funct7_supported_Q101H;
    logic i_encoding_supported_Q101H;
    logic branch_funct3_supported_Q101H;
    logic load_funct3_supported_Q101H;
    logic store_funct3_supported_Q101H;
    logic jalr_funct3_supported_Q101H;
    logic csr_funct3_supported_Q101H;
    logic baseline_decode_legal_Q101H;
    logic misc_mem_encoding_supported_Q101H;

    logic [3:0] dmem_byte_en_Q103H;
    logic       dmem_sign_ext_Q103H;

    // The decode record staged down the pipe alongside the datapath payload
    rv_pkg::t_dec_ctrl next_dec_ctrl_Q102H;
    rv_pkg::t_dec_ctrl dec_ctrl_Q102H;
    rv_pkg::t_dec_ctrl dec_ctrl_Q103H;
    rv_pkg::t_dec_ctrl dec_ctrl_Q104H;

    logic next_ctrl_valid_Q102H;
    logic next_ctrl_valid_Q103H;
    logic ctrl_valid_Q102H;
    logic ctrl_valid_Q103H;
    logic ctrl_valid_Q104H;

    logic is_branch_Q102H;
    logic is_jump_Q102H;
    logic branch_taken_Q102H;
    logic trap_redirect_Q102H;
    logic trap_Q102H;
    logic trap_Q103H;
    logic trap_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] trap_cause_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] trap_cause_Q104H;
    logic flush_Q101H;
    logic load_use_hazard_Q102H;
    logic stall_Q101H;
    logic pipe_hold;
    logic debug_memory_inflight;
    logic advance_Q102H;
    logic retire_valid_Q104H;

    //----------------------------------------------------------
    // Instruction fields
    //----------------------------------------------------------

    assign opcode_bits_Q101H = instruction_Q101H[6:0];
    assign funct3_Q101H      = instruction_Q101H[14:12];
    assign funct7_Q101H      = instruction_Q101H[31:25];
    assign opcode_Q101H      = rv_pkg::t_opcode'(opcode_bits_Q101H);

    //----------------------------------------------------------
    // Funct3 classification and operation decode
    //----------------------------------------------------------

    // Legal funct3 encodings for R/I-type ALU ops
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_ADD_SUB,
            rv_pkg::RV_FUNCT3_SLL,
            rv_pkg::RV_FUNCT3_SLT,
            rv_pkg::RV_FUNCT3_SLTU,
            rv_pkg::RV_FUNCT3_XOR,
            rv_pkg::RV_FUNCT3_SRL_SRA,
            rv_pkg::RV_FUNCT3_OR,
            rv_pkg::RV_FUNCT3_AND:     alu_funct3_supported_Q101H = 1'b1;
            default:           alu_funct3_supported_Q101H = 1'b0;
        endcase
    end

    // Legal funct3 encodings for branches (010 and 011 are reserved)
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_BEQ,
            rv_pkg::RV_FUNCT3_BNE,
            rv_pkg::RV_FUNCT3_BLT,
            rv_pkg::RV_FUNCT3_BGE,
            rv_pkg::RV_FUNCT3_BLTU,
            rv_pkg::RV_FUNCT3_BGEU: branch_funct3_supported_Q101H = 1'b1;
            default:        branch_funct3_supported_Q101H = 1'b0;
        endcase
    end

    // R-type ALU operation (funct7[5] picks SUB over ADD and SRA over SRL)
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_ADD_SUB: r_type_alu_op_Q101H = funct7_Q101H[5] ? rv_pkg::ALU_SUB : rv_pkg::ALU_ADD;
            rv_pkg::RV_FUNCT3_SLL:     r_type_alu_op_Q101H = rv_pkg::ALU_SLL;
            rv_pkg::RV_FUNCT3_SLT:     r_type_alu_op_Q101H = rv_pkg::ALU_SLT;
            rv_pkg::RV_FUNCT3_SLTU:    r_type_alu_op_Q101H = rv_pkg::ALU_SLTU;
            rv_pkg::RV_FUNCT3_XOR:     r_type_alu_op_Q101H = rv_pkg::ALU_XOR;
            rv_pkg::RV_FUNCT3_SRL_SRA: r_type_alu_op_Q101H = funct7_Q101H[5] ? rv_pkg::ALU_SRA : rv_pkg::ALU_SRL;
            rv_pkg::RV_FUNCT3_OR:      r_type_alu_op_Q101H = rv_pkg::ALU_OR;
            rv_pkg::RV_FUNCT3_AND:     r_type_alu_op_Q101H = rv_pkg::ALU_AND;
            default:           r_type_alu_op_Q101H = rv_pkg::ALU_ADD;
        endcase
    end

    // I-type ALU operation (no SUB, but SRAI still uses funct7[5])
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_ADD_SUB: i_type_alu_op_Q101H = rv_pkg::ALU_ADD;
            rv_pkg::RV_FUNCT3_SLL:     i_type_alu_op_Q101H = rv_pkg::ALU_SLL;
            rv_pkg::RV_FUNCT3_SLT:     i_type_alu_op_Q101H = rv_pkg::ALU_SLT;
            rv_pkg::RV_FUNCT3_SLTU:    i_type_alu_op_Q101H = rv_pkg::ALU_SLTU;
            rv_pkg::RV_FUNCT3_XOR:     i_type_alu_op_Q101H = rv_pkg::ALU_XOR;
            rv_pkg::RV_FUNCT3_SRL_SRA: i_type_alu_op_Q101H = funct7_Q101H[5] ? rv_pkg::ALU_SRA : rv_pkg::ALU_SRL;
            rv_pkg::RV_FUNCT3_OR:      i_type_alu_op_Q101H = rv_pkg::ALU_OR;
            rv_pkg::RV_FUNCT3_AND:     i_type_alu_op_Q101H = rv_pkg::ALU_AND;
            default:           i_type_alu_op_Q101H = rv_pkg::ALU_ADD;
        endcase
    end

    // Load/store access width (the unsigned variants are load-only)
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_MEM_BYTE:   mem_width_Q101H = rv_pkg::MEM_ACCESS_BYTE;
            rv_pkg::RV_FUNCT3_MEM_HALF:   mem_width_Q101H = rv_pkg::MEM_ACCESS_HALF;
            rv_pkg::RV_FUNCT3_MEM_WORD:   mem_width_Q101H = rv_pkg::MEM_ACCESS_WORD;
            rv_pkg::RV_FUNCT3_MEM_BYTE_U: mem_width_Q101H = rv_pkg::MEM_ACCESS_BYTE_U;
            rv_pkg::RV_FUNCT3_MEM_HALF_U: mem_width_Q101H = rv_pkg::MEM_ACCESS_HALF_U;
            default:              mem_width_Q101H = rv_pkg::MEM_ACCESS_NONE;
        endcase
    end

    // Branch kind for rv_exe to evaluate in Q102H (branch funct3, not ALU funct3)
    always_comb begin
        unique case (funct3_Q101H)
            rv_pkg::RV_FUNCT3_BEQ:  branch_kind_Q101H = rv_pkg::BRANCH_BEQ;
            rv_pkg::RV_FUNCT3_BNE:  branch_kind_Q101H = rv_pkg::BRANCH_BNE;
            rv_pkg::RV_FUNCT3_BLT:  branch_kind_Q101H = rv_pkg::BRANCH_BLT;
            rv_pkg::RV_FUNCT3_BGE:  branch_kind_Q101H = rv_pkg::BRANCH_BGE;
            rv_pkg::RV_FUNCT3_BLTU: branch_kind_Q101H = rv_pkg::BRANCH_BLTU;
            rv_pkg::RV_FUNCT3_BGEU: branch_kind_Q101H = rv_pkg::BRANCH_BGEU;
            default:        branch_kind_Q101H = rv_pkg::BRANCH_NONE;
        endcase
    end

    //----------------------------------------------------------
    // Main combinational logic
    //----------------------------------------------------------

    // RV32I decode plus the bounded machine CSR and mret subset.
    assign is_r_type_Q101H = opcode_Q101H == rv_pkg::OPCODE_R_OP;
    assign is_i_type_Q101H = opcode_Q101H == rv_pkg::OPCODE_I_OP;
    assign is_lui_Q101H    = opcode_Q101H == rv_pkg::OPCODE_LUI;
    assign is_auipc_Q101H  = opcode_Q101H == rv_pkg::OPCODE_AUIPC;
    assign is_branch_Q101H = opcode_Q101H == rv_pkg::OPCODE_BRANCH;
    assign is_load_Q101H   = opcode_Q101H == rv_pkg::OPCODE_LOAD;
    assign is_store_Q101H  = opcode_Q101H == rv_pkg::OPCODE_STORE;
    assign is_jal_Q101H    = opcode_Q101H == rv_pkg::OPCODE_JAL;
    assign is_jalr_Q101H   = opcode_Q101H == rv_pkg::OPCODE_JALR;
    assign is_jump_Q101H   = is_jal_Q101H || is_jalr_Q101H;
    assign is_misc_mem_Q101H = opcode_Q101H == rv_pkg::OPCODE_MISC_MEM;
    assign is_fence_Q101H =
        is_misc_mem_Q101H && (funct3_Q101H == rv_pkg::RV_FUNCT3_FENCE);
    assign is_fence_i_Q101H =
        is_misc_mem_Q101H && (funct3_Q101H == rv_pkg::RV_FUNCT3_FENCE_I);
    assign misc_mem_encoding_supported_Q101H =
        is_fence_Q101H || is_fence_i_Q101H;
    assign is_system_Q101H = opcode_Q101H == rv_pkg::OPCODE_SYSTEM;
    assign csr_funct3_supported_Q101H =
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRW)  ||
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRS)  ||
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRC)  ||
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRWI) ||
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRSI) ||
        (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRCI);
    assign is_csr_Q101H = is_system_Q101H && csr_funct3_supported_Q101H;
    assign is_mret_Q101H = instruction_Q101H == rv_pkg::RV_INSN_MRET;


    assign is_alu_class_Q101H =
        is_r_type_Q101H || is_i_type_Q101H || is_lui_Q101H || is_auipc_Q101H;
    assign is_writeback_op_Q101H =
        baseline_decode_legal_Q101H &&
        (is_alu_class_Q101H || is_load_Q101H || is_jump_Q101H || is_csr_Q101H);
    assign is_pc_relative_op_Q101H =
        is_auipc_Q101H || is_branch_Q101H || is_jal_Q101H;
    assign uses_imm_operand_Q101H =
        is_i_type_Q101H || is_lui_Q101H || is_auipc_Q101H || is_branch_Q101H ||
        is_load_Q101H || is_store_Q101H || is_jump_Q101H;


    assign r_funct7_supported_Q101H =
        ((funct3_Q101H == rv_pkg::RV_FUNCT3_ADD_SUB) ||
         (funct3_Q101H == rv_pkg::RV_FUNCT3_SRL_SRA))
            ? ((funct7_Q101H == 7'b0000000) ||
               (funct7_Q101H == 7'b0100000))
            : (funct7_Q101H == 7'b0000000);
    assign i_encoding_supported_Q101H =
        (funct3_Q101H == rv_pkg::RV_FUNCT3_SLL)
            ? (funct7_Q101H == 7'b0000000)
            : (funct3_Q101H == rv_pkg::RV_FUNCT3_SRL_SRA)
                ? ((funct7_Q101H == 7'b0000000) ||
                   (funct7_Q101H == 7'b0100000)) : 1'b1;
    // Reserved load widths are 011/110/111; stores also reject the unsigned ones
    assign load_funct3_supported_Q101H  = mem_width_Q101H != rv_pkg::MEM_ACCESS_NONE;
    assign store_funct3_supported_Q101H = (mem_width_Q101H == rv_pkg::MEM_ACCESS_BYTE) ||
                                          (mem_width_Q101H == rv_pkg::MEM_ACCESS_HALF) ||
                                          (mem_width_Q101H == rv_pkg::MEM_ACCESS_WORD);
    assign jalr_funct3_supported_Q101H  = funct3_Q101H == 3'b000;

    assign baseline_decode_legal_Q101H =
        (is_r_type_Q101H && alu_funct3_supported_Q101H && r_funct7_supported_Q101H) ||
        (is_i_type_Q101H && alu_funct3_supported_Q101H && i_encoding_supported_Q101H) ||
        is_lui_Q101H ||
        is_auipc_Q101H ||
        (is_branch_Q101H && branch_funct3_supported_Q101H) ||
        is_jal_Q101H ||
        (is_jalr_Q101H && jalr_funct3_supported_Q101H) ||
        (is_load_Q101H && load_funct3_supported_Q101H) ||
        (is_store_Q101H && store_funct3_supported_Q101H) ||
        is_csr_Q101H ||
        is_mret_Q101H ||
        misc_mem_encoding_supported_Q101H;

    //----------------------------------------------------------
    // Control record construction
    //----------------------------------------------------------

    assign ctrl_valid_Q101H = instruction_valid_Q101H;

    assign dec_ctrl_Q101H.rd     = instruction_Q101H[11:7];
    assign dec_ctrl_Q101H.rs1    = instruction_Q101H[19:15];
    assign dec_ctrl_Q101H.rs2    = instruction_Q101H[24:20];
    assign dec_ctrl_Q101H.opcode = opcode_Q101H;

    // JALR and loads/stores/ALU/branch read rs1; only R-type/branch/store need rs2
    assign dec_ctrl_Q101H.uses_rs1 =
        is_r_type_Q101H || is_i_type_Q101H || is_branch_Q101H ||
        is_load_Q101H || is_store_Q101H || is_jalr_Q101H ||
        (is_csr_Q101H && !funct3_Q101H[2]);
    assign dec_ctrl_Q101H.uses_rs2 =
        is_r_type_Q101H || is_branch_Q101H || is_store_Q101H;

    assign dec_ctrl_Q101H.imm_sel =
        (is_i_type_Q101H || is_load_Q101H || is_jalr_Q101H) ? rv_pkg::IMM_I_TYPE :
        (is_lui_Q101H || is_auipc_Q101H)                   ? rv_pkg::IMM_U_TYPE :
        is_branch_Q101H                                    ? rv_pkg::IMM_B_TYPE :
        is_store_Q101H                                     ? rv_pkg::IMM_S_TYPE :
        is_jal_Q101H                                       ? rv_pkg::IMM_J_TYPE :
                                                             rv_pkg::IMM_ZERO;

    assign dec_ctrl_Q101H.decode_class = !baseline_decode_legal_Q101H ? rv_pkg::CTRL_CLASS_ILLEGAL :
                                         is_alu_class_Q101H ? rv_pkg::CTRL_CLASS_ALU :
                                         is_branch_Q101H    ? rv_pkg::CTRL_CLASS_BRANCH :
                                         is_jump_Q101H      ? rv_pkg::CTRL_CLASS_JUMP :
                                         is_load_Q101H      ? rv_pkg::CTRL_CLASS_LOAD :
                                         is_store_Q101H     ? rv_pkg::CTRL_CLASS_STORE :
                                         (is_system_Q101H || is_misc_mem_Q101H)
                                                             ? rv_pkg::CTRL_CLASS_SYSTEM :
                                                              rv_pkg::CTRL_CLASS_ILLEGAL;

    // LUI uses zero+imm, AUIPC/branch/JAL use PC+imm, JALR/ALU use rs1
    assign dec_ctrl_Q101H.sel_alu_in1 = is_lui_Q101H            ? rv_pkg::ALU_SEL_ZERO :
                                        is_pc_relative_op_Q101H ? rv_pkg::ALU_SEL_PC :
                                                                  rv_pkg::ALU_SEL_RS1;
    assign dec_ctrl_Q101H.sel_alu_in2 = uses_imm_operand_Q101H ? rv_pkg::ALU_SEL_IMM : rv_pkg::ALU_SEL_RS2;

    assign dec_ctrl_Q101H.alu_op = is_r_type_Q101H ? r_type_alu_op_Q101H :
                                   is_i_type_Q101H ? i_type_alu_op_Q101H :
                                   is_lui_Q101H    ? rv_pkg::ALU_PASS_B :
                                                     rv_pkg::ALU_ADD;

    assign dec_ctrl_Q101H.branch_kind = (baseline_decode_legal_Q101H && is_branch_Q101H)
                                        ? branch_kind_Q101H :
                                        (baseline_decode_legal_Q101H && is_jump_Q101H)
                                        ? rv_pkg::BRANCH_ALWAYS :
                                                          rv_pkg::BRANCH_NONE;

    // The ALU computes rs1+imm as the access address for both directions
    assign dec_ctrl_Q101H.mem_cmd   = (baseline_decode_legal_Q101H && is_load_Q101H)
                                      ? rv_pkg::MEM_CMD_READ :
                                      (baseline_decode_legal_Q101H && is_store_Q101H)
                                      ? rv_pkg::MEM_CMD_WRITE :
                                                       rv_pkg::MEM_CMD_NONE;
    assign dec_ctrl_Q101H.mem_width = (baseline_decode_legal_Q101H &&
                                      (is_load_Q101H || is_store_Q101H)) ? mem_width_Q101H :
                                                                          rv_pkg::MEM_ACCESS_NONE;

    assign dec_ctrl_Q101H.wb_sel = !baseline_decode_legal_Q101H ? rv_pkg::WB_SEL_NONE :
                                   is_load_Q101H      ? rv_pkg::WB_SEL_MEM :
                                   is_jump_Q101H      ? rv_pkg::WB_SEL_PC_PLUS4 :
                                   is_csr_Q101H       ? rv_pkg::WB_SEL_CSR :
                                   is_alu_class_Q101H ? rv_pkg::WB_SEL_ALU :
                                                        rv_pkg::WB_SEL_NONE;
    assign dec_ctrl_Q101H.pc_sel = !baseline_decode_legal_Q101H ? rv_pkg::PC_SEL_PLUS4 :
                                   is_branch_Q101H ? rv_pkg::PC_SEL_BRANCH :
                                   is_jump_Q101H   ? rv_pkg::PC_SEL_JUMP :
                                   is_mret_Q101H   ? rv_pkg::PC_SEL_MRET :
                                                     rv_pkg::PC_SEL_PLUS4;

    assign dec_ctrl_Q101H.reg_write_en = is_writeback_op_Q101H;
    assign dec_ctrl_Q101H.csr_en       = is_csr_Q101H;
    assign dec_ctrl_Q101H.csr_op =
        ((funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRW) ||
         (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRWI)) ? rv_pkg::CSR_OP_WRITE :
        ((funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRS) ||
         (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRSI)) ? rv_pkg::CSR_OP_SET :
        ((funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRC) ||
         (funct3_Q101H == rv_pkg::RV_FUNCT3_CSRRCI)) ? rv_pkg::CSR_OP_CLEAR : rv_pkg::CSR_OP_NONE;
    assign dec_ctrl_Q101H.csr_addr     = instruction_Q101H[31:20];
    assign dec_ctrl_Q101H.csr_imm_en   = is_csr_Q101H && funct3_Q101H[2];
    assign dec_ctrl_Q101H.csr_imm      = instruction_Q101H[19:15];
    assign dec_ctrl_Q101H.is_mret      = is_mret_Q101H;

    // Invalid opcodes are only flagged once a real instruction is present.
    assign dec_ctrl_Q101H.illegal_instruction =
        instruction_valid_Q101H && !baseline_decode_legal_Q101H;

    //----------------------------------------------------------
    // Hazard, redirect, and hold decisions
    //----------------------------------------------------------

    // Stop fetch immediately, but let an older memory operation reach Q104H
    // before acknowledging the halt. Once acknowledged, every stage freezes.
    assign debug_memory_inflight =
        (ctrl_valid_Q102H && (dec_ctrl_Q102H.mem_cmd != rv_pkg::MEM_CMD_NONE)) ||
        (ctrl_valid_Q103H && (dec_ctrl_Q103H.mem_cmd != rv_pkg::MEM_CMD_NONE)) ||
        (ctrl_valid_Q104H && (dec_ctrl_Q104H.mem_cmd != rv_pkg::MEM_CMD_NONE));
    assign debug_halt_ack = debug_halt_req && !debug_memory_inflight;
    assign pipe_hold = debug_halt_ack;

    assign is_branch_Q102H = dec_ctrl_Q102H.decode_class == rv_pkg::CTRL_CLASS_BRANCH;
    assign is_jump_Q102H   = dec_ctrl_Q102H.decode_class == rv_pkg::CTRL_CLASS_JUMP;

    // Load-use hazard: a Q103H load has no result to forward yet, so the Q102H
    // consumer must repeat Q102H once
    assign load_use_hazard_Q102H =
        ctrl_valid_Q103H && (dec_ctrl_Q103H.mem_cmd == rv_pkg::MEM_CMD_READ) &&
        (dec_ctrl_Q103H.rd != rv_pkg::RV_REG_ZERO) &&
        ((dec_ctrl_Q102H.uses_rs1 && (dec_ctrl_Q102H.rs1 == dec_ctrl_Q103H.rd)) ||
         (dec_ctrl_Q102H.uses_rs2 && (dec_ctrl_Q102H.rs2 == dec_ctrl_Q103H.rd)));

    // Branch/jump taken detection - a stalled branch reads a pending load, so
    // its condition is not trustworthy until the replayed Q102H cycle
    assign branch_taken_Q102H =
        ctrl_valid_Q102H && !load_use_hazard_Q102H && !csr_resp_Q102H.redirect &&
        ((is_branch_Q102H && branch_cond_met_Q102H) || is_jump_Q102H);

    assign trap_redirect_Q102H = csr_resp_Q102H.redirect && ctrl_valid_Q102H &&
                                 !load_use_hazard_Q102H && !pipe_hold;
    assign trap_Q102H = trap_redirect_Q102H && !dec_ctrl_Q102H.is_mret;

    // Q100H and Q101H share a cycle, so a taken branch leaves exactly one
    // wrong-path instruction in Q101H to kill
    assign flush_Q101H = branch_taken_Q102H || trap_redirect_Q102H;

    assign stall_Q101H   = load_use_hazard_Q102H;
    assign advance_Q102H = !pipe_hold && !load_use_hazard_Q102H;

    // Insert a bubble on flush (Q102H) and on stall (Q103H)
    assign next_dec_ctrl_Q102H   = flush_Q101H ? '0 : dec_ctrl_Q101H;
    assign next_ctrl_valid_Q102H = ctrl_valid_Q101H && !flush_Q101H;
    assign next_ctrl_valid_Q103H = ctrl_valid_Q102H && !load_use_hazard_Q102H;

    //----------------------------------------------------------
    // Control pipeline
    //----------------------------------------------------------

    // Q101H -> Q102H: a load-use stall holds this stage, everything else advances
    `DFF_RST_EN(dec_ctrl_Q102H, next_dec_ctrl_Q102H, clk, advance_Q102H, rst, '0)
    `DFF_RST_EN(ctrl_valid_Q102H, next_ctrl_valid_Q102H, clk, advance_Q102H, rst, 1'b0)

    // Q102H -> Q103H
    `DFF_RST_EN(dec_ctrl_Q103H, dec_ctrl_Q102H, clk, !pipe_hold, rst, '0)
    `DFF_RST_EN(ctrl_valid_Q103H, next_ctrl_valid_Q103H, clk, !pipe_hold, rst, 1'b0)

    `DFF_RST_EN(trap_Q103H, trap_Q102H, clk, !pipe_hold, rst, 1'b0)
    `DFF_RST_EN(trap_cause_Q103H, csr_resp_Q102H.trap_cause, clk, !pipe_hold, rst, '0)
    // Q103H -> Q104H
    `DFF_RST_EN(dec_ctrl_Q104H, dec_ctrl_Q103H, clk, !pipe_hold, rst, '0)
    `DFF_RST_EN(ctrl_valid_Q104H, ctrl_valid_Q103H, clk, !pipe_hold, rst, 1'b0)

    `DFF_RST_EN(trap_Q104H, trap_Q103H, clk, !pipe_hold, rst, 1'b0)
    `DFF_RST_EN(trap_cause_Q104H, trap_cause_Q103H, clk, !pipe_hold, rst, '0)
    //----------------------------------------------------------
    // Commit qualification
    //----------------------------------------------------------

    // Only a real, non-speculative, non-held payload may retire (flushed and
    // stalled slots already cleared their valid bit upstream)
    assign retire_valid_Q104H = ctrl_valid_Q104H && !pipe_hold;

    //----------------------------------------------------------
    // Fetch-stage control
    //----------------------------------------------------------

    assign ready_Q101H = !debug_halt_req && !stall_Q101H;

    assign if_ctrl.ready_Q100H                     = ready_Q101H;
    assign if_ctrl.ready_Q101H                     = ready_Q101H;
    assign if_ctrl.sel_next_pc_branch_target_Q102H = branch_taken_Q102H;

    assign if_ctrl.trap_redirect_Q102H             = trap_redirect_Q102H;
    assign if_ctrl.redirect_pc_Q102H               = csr_resp_Q102H.redirect_pc;
    //----------------------------------------------------------
    // Execute-stage control
    //----------------------------------------------------------

    assign exe_ctrl_Q102H.ready_Q102H = !pipe_hold;
    assign exe_ctrl_Q102H.load_use_stall_Q102H = load_use_hazard_Q102H;

    assign exe_ctrl_Q102H.valid_Q102H = ctrl_valid_Q102H;
    // Source/destination indexes the forwarding unit in rv_exe compares
    assign exe_ctrl_Q102H.rs1_Q102H = dec_ctrl_Q102H.rs1;
    assign exe_ctrl_Q102H.rs2_Q102H = dec_ctrl_Q102H.rs2;
    assign exe_ctrl_Q102H.rd_Q103H  = dec_ctrl_Q103H.rd;
    assign exe_ctrl_Q102H.rd_Q104H  = dec_ctrl_Q104H.rd;

    // A Q103H load has no result yet, so it must never forward (the load-use
    // stall covers that case instead)
    assign exe_ctrl_Q102H.reg_write_en_Q103H =
        ctrl_valid_Q103H && !trap_Q103H && dec_ctrl_Q103H.reg_write_en &&
        (dec_ctrl_Q103H.mem_cmd != rv_pkg::MEM_CMD_READ);
    assign exe_ctrl_Q102H.reg_write_en_Q104H =
        ctrl_valid_Q104H && !trap_Q104H && dec_ctrl_Q104H.reg_write_en;

    assign exe_ctrl_Q102H.sel_alu_in1_Q102H         = dec_ctrl_Q102H.sel_alu_in1;
    assign exe_ctrl_Q102H.sel_alu_in2_Q102H         = dec_ctrl_Q102H.sel_alu_in2;
    assign exe_ctrl_Q102H.alu_op_Q102H              = dec_ctrl_Q102H.alu_op;
    assign exe_ctrl_Q102H.branch_kind_Q102H         = dec_ctrl_Q102H.branch_kind;
    assign exe_ctrl_Q102H.mem_cmd_Q102H             = dec_ctrl_Q102H.mem_cmd;
    assign exe_ctrl_Q102H.mem_width_Q102H           = dec_ctrl_Q102H.mem_width;
    // JAL and JALR share PC_SEL_JUMP; only JALR forms the target from rs1+imm
    assign exe_ctrl_Q102H.is_jalr_Q102H = dec_ctrl_Q102H.opcode == rv_pkg::OPCODE_JALR;
    assign exe_ctrl_Q102H.csr_en_Q102H              = dec_ctrl_Q102H.csr_en;
    assign exe_ctrl_Q102H.csr_op_Q102H              = dec_ctrl_Q102H.csr_op;
    assign exe_ctrl_Q102H.csr_addr_Q102H            = dec_ctrl_Q102H.csr_addr;
    assign exe_ctrl_Q102H.csr_imm_en_Q102H          = dec_ctrl_Q102H.csr_imm_en;
    assign exe_ctrl_Q102H.csr_imm_Q102H             = dec_ctrl_Q102H.csr_imm;
    assign exe_ctrl_Q102H.illegal_instruction_Q102H = dec_ctrl_Q102H.illegal_instruction;
    assign exe_ctrl_Q102H.is_mret_Q102H             = dec_ctrl_Q102H.is_mret;

    //----------------------------------------------------------
    // Memory-stage control
    //----------------------------------------------------------

    assign ma_ctrl_Q103H.ready_Q103H      = !pipe_hold;
    assign ma_ctrl_Q103H.sel_wb_Q103H     = dec_ctrl_Q103H.wb_sel;
    assign ma_ctrl_Q103H.dmem_rd_en_Q103H =
        ctrl_valid_Q103H && !trap_Q103H &&
        (dec_ctrl_Q103H.mem_cmd == rv_pkg::MEM_CMD_READ);
    assign ma_ctrl_Q103H.dmem_wr_en_Q103H =
        ctrl_valid_Q103H && !trap_Q103H &&
        (dec_ctrl_Q103H.mem_cmd == rv_pkg::MEM_CMD_WRITE);

    // Byte enables are width-relative; the memory side shifts them by the access
    // offset, so this stays a pure decode of `mem_width`
    always_comb begin
        unique case (dec_ctrl_Q103H.mem_width)
            rv_pkg::MEM_ACCESS_BYTE,
            rv_pkg::MEM_ACCESS_BYTE_U: dmem_byte_en_Q103H = rv_pkg::MEM_BYTE_EN_BYTE;
            rv_pkg::MEM_ACCESS_HALF,
            rv_pkg::MEM_ACCESS_HALF_U: dmem_byte_en_Q103H = rv_pkg::MEM_BYTE_EN_HALF;
            rv_pkg::MEM_ACCESS_WORD:   dmem_byte_en_Q103H = rv_pkg::MEM_BYTE_EN_WORD;
            default:           dmem_byte_en_Q103H = rv_pkg::MEM_BYTE_EN_NONE;
        endcase
    end

    // Only the signed narrow widths sign extend the returned load data
    assign dmem_sign_ext_Q103H = (dec_ctrl_Q103H.mem_width == rv_pkg::MEM_ACCESS_BYTE) ||
                                 (dec_ctrl_Q103H.mem_width == rv_pkg::MEM_ACCESS_HALF);

    assign ma_ctrl_Q103H.dmem_byte_en_Q103H  = dmem_byte_en_Q103H;
    assign ma_ctrl_Q103H.dmem_sign_ext_Q103H = dmem_sign_ext_Q103H;

    //----------------------------------------------------------
    // Writeback-stage control
    //----------------------------------------------------------

    // A register write is only allowed on a payload that actually retires
    assign wb_ctrl_Q104H.ready_Q104H        = !pipe_hold;
    assign wb_ctrl_Q104H.sel_wb_Q104H       = dec_ctrl_Q104H.wb_sel;
    assign wb_ctrl_Q104H.rd_Q104H           = dec_ctrl_Q104H.rd;
    assign wb_ctrl_Q104H.reg_write_en_Q104H = retire_valid_Q104H &&
                                               !trap_Q104H && dec_ctrl_Q104H.reg_write_en;
    assign wb_ctrl_Q104H.trap_Q104H = trap_Q104H;
    assign wb_ctrl_Q104H.trap_cause_Q104H = trap_Q104H ? trap_cause_Q104H : '0;
    assign wb_ctrl_Q104H.retire_valid_Q104H = retire_valid_Q104H;

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(rv_ctrl_branch_taken_known, clk, rst, branch_taken_Q102H)
    `FROG_ASSERT_KNOWN(rv_ctrl_retire_valid_known, clk, rst, retire_valid_Q104H)

    // A branch redirect and a load-use stall must not fight over the same slot.
    `FROG_ASSERT_NEVER(rv_ctrl_no_redirect_during_stall, clk, rst,
                       (branch_taken_Q102H || trap_redirect_Q102H) &&
                       load_use_hazard_Q102H)
    `FROG_ASSERT_NEVER(rv_ctrl_no_competing_redirects, clk, rst,
                       branch_taken_Q102H && trap_redirect_Q102H)

    // Debug hold must neither retire nor write architectural state.
    `FROG_ASSERT_NEVER(rv_ctrl_no_retire_while_held, clk, rst,
                       pipe_hold && retire_valid_Q104H)
    `FROG_ASSERT_STABLE_WHEN(rv_ctrl_ctrl_stable_while_held, clk, rst,
                             pipe_hold, dec_ctrl_Q104H)

    // A stalled Q102H slot must hold its control payload, not mutate it.
    `FROG_ASSERT_STABLE_WHEN(rv_ctrl_ctrl_stable_while_stalled, clk, rst,
                             load_use_hazard_Q102H, dec_ctrl_Q102H)

    // The memory command is one direction at a time.
    `FROG_ASSERT_NEVER(rv_ctrl_no_dual_dmem_command, clk, rst,
                       ma_ctrl_Q103H.dmem_rd_en_Q103H &&
                       ma_ctrl_Q103H.dmem_wr_en_Q103H)
    `FROG_ASSERT(rv_ctrl_trap_suppresses_dmem, clk, rst,
                 trap_Q103H |->
                    (!ma_ctrl_Q103H.dmem_rd_en_Q103H &&
                     !ma_ctrl_Q103H.dmem_wr_en_Q103H))
    `FROG_ASSERT(rv_ctrl_trap_suppresses_writeback, clk, rst,
                 trap_Q104H |-> !wb_ctrl_Q104H.reg_write_en_Q104H)



    // Every issued access must name a width, so the memory side has byte lanes.
    `FROG_ASSERT(rv_ctrl_dmem_byte_en_legal, clk, rst,
                 (ma_ctrl_Q103H.dmem_rd_en_Q103H ||
                  ma_ctrl_Q103H.dmem_wr_en_Q103H) |->
                     (dmem_byte_en_Q103H != rv_pkg::MEM_BYTE_EN_NONE))

    // A store has no destination register.
    `FROG_ASSERT_NEVER(rv_ctrl_no_store_writeback, clk, rst,
                       (dec_ctrl_Q104H.decode_class == rv_pkg::CTRL_CLASS_STORE) &&
                       wb_ctrl_Q104H.reg_write_en_Q104H)

endmodule
