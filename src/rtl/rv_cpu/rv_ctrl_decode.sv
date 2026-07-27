// FROG RV CPU baseline control decoder.
// Produces package-owned control records for the issue #12 datapath slice.

module rv_ctrl_decode
    import rv_pkg::*;
(
    input  logic                 instruction_valid_Q101H,
    input  logic [RV_INSN_W-1:0] instruction_Q101H,

    output t_ctrl                ctrl_Q101H,
    output logic                 ctrl_valid_Q101H
);

    logic [6:0] opcode;
    logic [2:0] funct3;
    logic       funct7_alt;

    assign opcode = instruction_Q101H[6:0];
    assign funct3 = instruction_Q101H[14:12];
    assign funct7_alt = instruction_Q101H[30];

    always_comb begin
        ctrl_Q101H = '0;
        ctrl_Q101H.rd = instruction_Q101H[11:7];
        ctrl_Q101H.rs1 = instruction_Q101H[19:15];
        ctrl_Q101H.rs2 = instruction_Q101H[24:20];
        ctrl_Q101H.opcode = t_opcode'(opcode);
        ctrl_Q101H.imm_sel = IMM_ZERO;
        ctrl_Q101H.alu_op = ALU_ADD;
        ctrl_Q101H.branch_kind = BRANCH_NONE;
        ctrl_Q101H.mem_cmd = MEM_CMD_NONE;
        ctrl_Q101H.mem_width = MEM_ACCESS_NONE;
        ctrl_Q101H.wb_sel = WB_SEL_NONE;
        ctrl_Q101H.pc_sel = PC_SEL_PLUS4;
        ctrl_Q101H.decode_class = CTRL_CLASS_ILLEGAL;
        ctrl_Q101H.illegal_instruction = instruction_valid_Q101H;
        ctrl_Q101H.sel_alu_in1 = ALU_SEL_RS1;
        ctrl_Q101H.sel_alu_in2 = ALU_SEL_RS2;

        unique case (t_opcode'(opcode))
            OPCODE_R_OP: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_ALU;
                ctrl_Q101H.uses_rs1 = 1'b1;
                ctrl_Q101H.uses_rs2 = 1'b1;
                ctrl_Q101H.reg_write_en = 1'b1;
                ctrl_Q101H.wb_sel = WB_SEL_ALU;
                ctrl_Q101H.illegal_instruction = 1'b0;
                unique case (funct3)
                    RV_FUNCT3_ADD_SUB: ctrl_Q101H.alu_op =
                        funct7_alt ? ALU_SUB : ALU_ADD;
                    RV_FUNCT3_SLL:     ctrl_Q101H.alu_op = ALU_SLL;
                    RV_FUNCT3_SLT:     ctrl_Q101H.alu_op = ALU_SLT;
                    RV_FUNCT3_SLTU:    ctrl_Q101H.alu_op = ALU_SLTU;
                    RV_FUNCT3_XOR:     ctrl_Q101H.alu_op = ALU_XOR;
                    RV_FUNCT3_SRL_SRA: ctrl_Q101H.alu_op =
                        funct7_alt ? ALU_SRA : ALU_SRL;
                    RV_FUNCT3_OR:      ctrl_Q101H.alu_op = ALU_OR;
                    RV_FUNCT3_AND:     ctrl_Q101H.alu_op = ALU_AND;
                    default:           ctrl_Q101H.illegal_instruction = 1'b1;
                endcase
            end

            OPCODE_I_OP: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_ALU;
                ctrl_Q101H.uses_rs1 = 1'b1;
                ctrl_Q101H.imm_sel = IMM_I_TYPE;
                ctrl_Q101H.sel_alu_in2 = ALU_SEL_IMM;
                ctrl_Q101H.reg_write_en = 1'b1;
                ctrl_Q101H.wb_sel = WB_SEL_ALU;
                ctrl_Q101H.illegal_instruction = 1'b0;
                unique case (funct3)
                    RV_FUNCT3_ADD_SUB: ctrl_Q101H.alu_op = ALU_ADD;
                    RV_FUNCT3_SLL:     ctrl_Q101H.alu_op = ALU_SLL;
                    RV_FUNCT3_SLT:     ctrl_Q101H.alu_op = ALU_SLT;
                    RV_FUNCT3_SLTU:    ctrl_Q101H.alu_op = ALU_SLTU;
                    RV_FUNCT3_XOR:     ctrl_Q101H.alu_op = ALU_XOR;
                    RV_FUNCT3_SRL_SRA: ctrl_Q101H.alu_op =
                        funct7_alt ? ALU_SRA : ALU_SRL;
                    RV_FUNCT3_OR:      ctrl_Q101H.alu_op = ALU_OR;
                    RV_FUNCT3_AND:     ctrl_Q101H.alu_op = ALU_AND;
                    default:           ctrl_Q101H.illegal_instruction = 1'b1;
                endcase
            end

            OPCODE_LUI: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_ALU;
                ctrl_Q101H.imm_sel = IMM_U_TYPE;
                ctrl_Q101H.sel_alu_in1 = ALU_SEL_ZERO;
                ctrl_Q101H.sel_alu_in2 = ALU_SEL_IMM;
                ctrl_Q101H.alu_op = ALU_PASS_B;
                ctrl_Q101H.reg_write_en = 1'b1;
                ctrl_Q101H.wb_sel = WB_SEL_ALU;
                ctrl_Q101H.illegal_instruction = 1'b0;
            end

            OPCODE_AUIPC: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_ALU;
                ctrl_Q101H.imm_sel = IMM_U_TYPE;
                ctrl_Q101H.sel_alu_in1 = ALU_SEL_PC;
                ctrl_Q101H.sel_alu_in2 = ALU_SEL_IMM;
                ctrl_Q101H.alu_op = ALU_ADD;
                ctrl_Q101H.reg_write_en = 1'b1;
                ctrl_Q101H.wb_sel = WB_SEL_ALU;
                ctrl_Q101H.illegal_instruction = 1'b0;
            end

            OPCODE_BRANCH: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_BRANCH;
                ctrl_Q101H.uses_rs1 = 1'b1;
                ctrl_Q101H.uses_rs2 = 1'b1;
                ctrl_Q101H.imm_sel = IMM_B_TYPE;
                ctrl_Q101H.sel_alu_in1 = ALU_SEL_PC;
                ctrl_Q101H.sel_alu_in2 = ALU_SEL_IMM;
                ctrl_Q101H.alu_op = ALU_ADD;
                ctrl_Q101H.illegal_instruction = 1'b0;
                unique case (funct3)
                    RV_FUNCT3_ADD_SUB: ctrl_Q101H.branch_kind = BRANCH_BEQ;
                    RV_FUNCT3_SLL:     ctrl_Q101H.branch_kind = BRANCH_BNE;
                    RV_FUNCT3_SLT:     ctrl_Q101H.branch_kind = BRANCH_BLT;
                    RV_FUNCT3_SLTU:    ctrl_Q101H.branch_kind = BRANCH_BLTU;
                    RV_FUNCT3_SRL_SRA: ctrl_Q101H.branch_kind = BRANCH_BGE;
                    RV_FUNCT3_OR:      ctrl_Q101H.branch_kind = BRANCH_BGEU;
                    default:           ctrl_Q101H.illegal_instruction = 1'b1;
                endcase
            end

            default: begin
                ctrl_Q101H.decode_class = CTRL_CLASS_ILLEGAL;
            end
        endcase
    end

    assign ctrl_valid_Q101H = instruction_valid_Q101H;

endmodule
