// Control decode (Q101H stage)
//----------------------------------------------------------
// 1. Split the instruction into opcode, register, and funct fields.
// 2. Classify the baseline ALU/LUI/AUIPC/branch instructions.
// 3. Produce package-owned control records for the datapath.
//----------------------------------------------------------

module rv_ctrl_decode
    import rv_pkg::*;
(
    input  logic                 instruction_valid_Q101H,
    input  logic [RV_INSN_W-1:0] instruction_Q101H,

    output t_ctrl                ctrl_Q101H,
    output logic                 ctrl_valid_Q101H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [6:0] opcode_bits_Q101H;
    logic [2:0] funct3_Q101H;
    logic       funct7_alt_Q101H;

    t_opcode      opcode_Q101H;
    t_alu_op      r_type_alu_op_Q101H;
    t_alu_op      i_type_alu_op_Q101H;
    t_branch_kind branch_kind_Q101H;

    logic is_r_type_Q101H;
    logic is_i_type_Q101H;
    logic is_lui_Q101H;
    logic is_auipc_Q101H;
    logic is_branch_Q101H;
    logic is_alu_class_Q101H;
    logic is_writeback_op_Q101H;
    logic is_pc_relative_op_Q101H;
    logic uses_imm_operand_Q101H;
    logic alu_funct3_supported_Q101H;
    logic branch_funct3_supported_Q101H;
    logic baseline_decode_legal_Q101H;

    //----------------------------------------------------------
    // Decode helper functions
    //----------------------------------------------------------

    function automatic logic alu_funct3_supported(
        input logic [2:0] funct3
    );
        unique case (funct3)
            RV_FUNCT3_ADD_SUB,
            RV_FUNCT3_SLL,
            RV_FUNCT3_SLT,
            RV_FUNCT3_SLTU,
            RV_FUNCT3_XOR,
            RV_FUNCT3_SRL_SRA,
            RV_FUNCT3_OR,
            RV_FUNCT3_AND:     alu_funct3_supported = 1'b1;
            default:           alu_funct3_supported = 1'b0;
        endcase
    endfunction

    function automatic logic branch_funct3_supported(
        input logic [2:0] funct3
    );
        unique case (funct3)
            RV_FUNCT3_ADD_SUB,
            RV_FUNCT3_SLL,
            RV_FUNCT3_SLT,
            RV_FUNCT3_SLTU,
            RV_FUNCT3_SRL_SRA,
            RV_FUNCT3_OR:      branch_funct3_supported = 1'b1;
            default:           branch_funct3_supported = 1'b0;
        endcase
    endfunction

    function automatic t_alu_op r_type_alu_op(
        input logic [2:0] funct3,
        input logic       funct7_alt
    );
        unique case (funct3)
            RV_FUNCT3_ADD_SUB: r_type_alu_op = funct7_alt ? ALU_SUB :
                                                            ALU_ADD;
            RV_FUNCT3_SLL:     r_type_alu_op = ALU_SLL;
            RV_FUNCT3_SLT:     r_type_alu_op = ALU_SLT;
            RV_FUNCT3_SLTU:    r_type_alu_op = ALU_SLTU;
            RV_FUNCT3_XOR:     r_type_alu_op = ALU_XOR;
            RV_FUNCT3_SRL_SRA: r_type_alu_op = funct7_alt ? ALU_SRA :
                                                            ALU_SRL;
            RV_FUNCT3_OR:      r_type_alu_op = ALU_OR;
            RV_FUNCT3_AND:     r_type_alu_op = ALU_AND;
            default:           r_type_alu_op = ALU_ADD;
        endcase
    endfunction

    function automatic t_alu_op i_type_alu_op(
        input logic [2:0] funct3,
        input logic       funct7_alt
    );
        unique case (funct3)
            RV_FUNCT3_ADD_SUB: i_type_alu_op = ALU_ADD;
            RV_FUNCT3_SLL:     i_type_alu_op = ALU_SLL;
            RV_FUNCT3_SLT:     i_type_alu_op = ALU_SLT;
            RV_FUNCT3_SLTU:    i_type_alu_op = ALU_SLTU;
            RV_FUNCT3_XOR:     i_type_alu_op = ALU_XOR;
            RV_FUNCT3_SRL_SRA: i_type_alu_op = funct7_alt ? ALU_SRA :
                                                            ALU_SRL;
            RV_FUNCT3_OR:      i_type_alu_op = ALU_OR;
            RV_FUNCT3_AND:     i_type_alu_op = ALU_AND;
            default:           i_type_alu_op = ALU_ADD;
        endcase
    endfunction

    function automatic t_branch_kind branch_kind_from_funct3(
        input logic [2:0] funct3
    );
        unique case (funct3)
            RV_FUNCT3_ADD_SUB: branch_kind_from_funct3 = BRANCH_BEQ;
            RV_FUNCT3_SLL:     branch_kind_from_funct3 = BRANCH_BNE;
            RV_FUNCT3_SLT:     branch_kind_from_funct3 = BRANCH_BLT;
            RV_FUNCT3_SLTU:    branch_kind_from_funct3 = BRANCH_BLTU;
            RV_FUNCT3_SRL_SRA: branch_kind_from_funct3 = BRANCH_BGE;
            RV_FUNCT3_OR:      branch_kind_from_funct3 = BRANCH_BGEU;
            default:           branch_kind_from_funct3 = BRANCH_NONE;
        endcase
    endfunction

    //----------------------------------------------------------
    // Instruction fields
    //----------------------------------------------------------

    assign opcode_bits_Q101H = instruction_Q101H[6:0];
    assign funct3_Q101H      = instruction_Q101H[14:12];
    assign funct7_alt_Q101H  = instruction_Q101H[30];
    assign opcode_Q101H      = t_opcode'(opcode_bits_Q101H);

    //----------------------------------------------------------
    // Main combinational logic
    //----------------------------------------------------------

    // The issue #12 baseline decodes only ALU, LUI, AUIPC, and branch classes.
    assign is_r_type_Q101H = opcode_Q101H == OPCODE_R_OP;
    assign is_i_type_Q101H = opcode_Q101H == OPCODE_I_OP;
    assign is_lui_Q101H    = opcode_Q101H == OPCODE_LUI;
    assign is_auipc_Q101H  = opcode_Q101H == OPCODE_AUIPC;
    assign is_branch_Q101H = opcode_Q101H == OPCODE_BRANCH;

    assign is_alu_class_Q101H =
        is_r_type_Q101H || is_i_type_Q101H || is_lui_Q101H || is_auipc_Q101H;
    assign is_writeback_op_Q101H = is_alu_class_Q101H;
    assign is_pc_relative_op_Q101H = is_auipc_Q101H || is_branch_Q101H;
    assign uses_imm_operand_Q101H =
        is_i_type_Q101H || is_lui_Q101H || is_auipc_Q101H || is_branch_Q101H;

    assign alu_funct3_supported_Q101H    = alu_funct3_supported(funct3_Q101H);
    assign branch_funct3_supported_Q101H = branch_funct3_supported(funct3_Q101H);

    assign baseline_decode_legal_Q101H =
        (is_r_type_Q101H && alu_funct3_supported_Q101H) ||
        (is_i_type_Q101H && alu_funct3_supported_Q101H) ||
        is_lui_Q101H ||
        is_auipc_Q101H ||
        (is_branch_Q101H && branch_funct3_supported_Q101H);

    assign r_type_alu_op_Q101H = r_type_alu_op(funct3_Q101H, funct7_alt_Q101H);
    assign i_type_alu_op_Q101H = i_type_alu_op(funct3_Q101H, funct7_alt_Q101H);
    assign branch_kind_Q101H   = branch_kind_from_funct3(funct3_Q101H);

    //----------------------------------------------------------
    // Control record construction
    //----------------------------------------------------------

    assign ctrl_valid_Q101H = instruction_valid_Q101H;

    assign ctrl_Q101H.rd     = instruction_Q101H[11:7];
    assign ctrl_Q101H.rs1    = instruction_Q101H[19:15];
    assign ctrl_Q101H.rs2    = instruction_Q101H[24:20];
    assign ctrl_Q101H.opcode = opcode_Q101H;

    assign ctrl_Q101H.uses_rs1 =
        is_r_type_Q101H || is_i_type_Q101H || is_branch_Q101H;
    assign ctrl_Q101H.uses_rs2 = is_r_type_Q101H || is_branch_Q101H;

    assign ctrl_Q101H.imm_sel = is_i_type_Q101H                  ? IMM_I_TYPE :
                                (is_lui_Q101H || is_auipc_Q101H) ? IMM_U_TYPE :
                                is_branch_Q101H                  ? IMM_B_TYPE :
                                                                   IMM_ZERO;

    assign ctrl_Q101H.decode_class = is_alu_class_Q101H ? CTRL_CLASS_ALU :
                                     is_branch_Q101H    ? CTRL_CLASS_BRANCH :
                                                          CTRL_CLASS_ILLEGAL;

    // LUI uses zero+imm, AUIPC/branch use PC+imm, and ALU ops use rs1/rs2.
    assign ctrl_Q101H.sel_alu_in1 = is_lui_Q101H            ? ALU_SEL_ZERO :
                                    is_pc_relative_op_Q101H ? ALU_SEL_PC :
                                                              ALU_SEL_RS1;
    assign ctrl_Q101H.sel_alu_in2 = uses_imm_operand_Q101H ? ALU_SEL_IMM :
                                                              ALU_SEL_RS2;

    assign ctrl_Q101H.alu_op = is_r_type_Q101H ? r_type_alu_op_Q101H :
                               is_i_type_Q101H ? i_type_alu_op_Q101H :
                               is_lui_Q101H    ? ALU_PASS_B :
                                                  ALU_ADD;

    assign ctrl_Q101H.branch_kind = is_branch_Q101H ? branch_kind_Q101H :
                                                       BRANCH_NONE;
    assign ctrl_Q101H.mem_cmd     = MEM_CMD_NONE;
    assign ctrl_Q101H.mem_width   = MEM_ACCESS_NONE;
    assign ctrl_Q101H.wb_sel      = is_writeback_op_Q101H ? WB_SEL_ALU :
                                                              WB_SEL_NONE;
    assign ctrl_Q101H.pc_sel      = PC_SEL_PLUS4;

    assign ctrl_Q101H.reg_write_en = is_writeback_op_Q101H;
    assign ctrl_Q101H.csr_en       = 1'b0;
    assign ctrl_Q101H.csr_op       = CSR_OP_NONE;
    assign ctrl_Q101H.csr_addr     = '0;
    assign ctrl_Q101H.csr_imm_en   = 1'b0;
    assign ctrl_Q101H.csr_imm      = '0;
    assign ctrl_Q101H.is_mret      = 1'b0;

    // Invalid opcodes are only flagged once a real instruction is present.
    assign ctrl_Q101H.illegal_instruction =
        instruction_valid_Q101H && !baseline_decode_legal_Q101H;

endmodule
