package rv_cpu_tb_pkg;
    import rv_pkg::*;

    // Storage covers architectural IMEM; each debug load remains bounded by
    // its descriptor-provided image length or the legacy smoke default.
    localparam int RV_CPU_TB_IMEM_WORDS = FROG_IMEM_SIZE_WORDS;
    localparam int RV_CPU_TB_DEFAULT_LOAD_WORDS = 256;
    localparam int RV_CPU_TB_EXPECTED_RETIRES = 36;
    localparam int RV_CPU_TB_TIMEOUT_CYCLES = 4000;
    localparam logic [RV_INSN_W-1:0] RV_CPU_TB_NOP = 32'h0000_0013;
    localparam logic [6:0] RV32I_FUNCT7_BASE = 7'b0000000;
    localparam logic [6:0] RV32I_FUNCT7_SUB_SRA = 7'b0100000;
    localparam logic [6:0] RV32I_FUNCT7_M_EXTENSION = 7'b0000001;

    typedef struct {
        string                instruction_kind;
        string                category;
        logic [RV_ADDR_W-1:0] pc;
        logic [RV_INSN_W-1:0] instruction;
        logic                 rf_write_en;
        logic [4:0]           rf_rd;
        logic [RV_XLEN-1:0]   rf_data;
        logic                 mem_valid;
        logic                 mem_write;
        logic [RV_ADDR_W-1:0] mem_addr;
        logic [RV_XLEN-1:0]   mem_wdata;
        logic [RV_XLEN-1:0]   mem_rdata;
        logic [3:0]           mem_byte_en;
        logic                 csr_valid;
        logic                 csr_write;
        logic [11:0]          csr_addr;
        logic [RV_XLEN-1:0]   csr_rdata;
        logic [RV_XLEN-1:0]   csr_wdata;
        logic                 trap;
        logic [RV_XLEN-1:0]   trap_cause;
    } t_rv_cpu_expect;

    typedef enum {
        RV32I_INSTR_ILLEGAL,
        RV32I_INSTR_LUI,
        RV32I_INSTR_AUIPC,
        RV32I_INSTR_ADDI,
        RV32I_INSTR_SLTI,
        RV32I_INSTR_SLTIU,
        RV32I_INSTR_XORI,
        RV32I_INSTR_ORI,
        RV32I_INSTR_ANDI,
        RV32I_INSTR_SLLI,
        RV32I_INSTR_SRLI,
        RV32I_INSTR_SRAI,
        RV32I_INSTR_ADD,
        RV32I_INSTR_SUB,
        RV32I_INSTR_SLL,
        RV32I_INSTR_SLT,
        RV32I_INSTR_SLTU,
        RV32I_INSTR_XOR,
        RV32I_INSTR_SRL,
        RV32I_INSTR_SRA,
        RV32I_INSTR_OR,
        RV32I_INSTR_AND,
        RV32I_INSTR_BEQ,
        RV32I_INSTR_BNE,
        RV32I_INSTR_BLT,
        RV32I_INSTR_BGE,
        RV32I_INSTR_BLTU,
        RV32I_INSTR_BGEU,
        RV32I_INSTR_JAL,
        RV32I_INSTR_JALR,
        RV32I_INSTR_LB,
        RV32I_INSTR_LH,
        RV32I_INSTR_LW,
        RV32I_INSTR_LBU,
        RV32I_INSTR_LHU,
        RV32I_INSTR_SB,
        RV32I_INSTR_SH,
        RV32I_INSTR_SW,
        RV32I_INSTR_CSRRW,
        RV32I_INSTR_CSRRS,
        RV32I_INSTR_CSRRC,
        RV32I_INSTR_CSRRWI,
        RV32I_INSTR_CSRRSI,
        RV32I_INSTR_CSRRCI,
        RV32I_INSTR_MRET,
        RV32I_INSTR_FENCE,
        RV32I_INSTR_FENCE_I
    } t_rv32i_instruction;

    function automatic t_rv32i_instruction decode_instruction(
        logic [RV_INSN_W-1:0] instruction
    );
        t_opcode opcode;
        logic [2:0] funct3;
        logic [6:0] funct7;

        opcode = t_opcode'(instruction[6:0]);
        funct3 = instruction[14:12];
        funct7 = instruction[31:25];

        case (opcode)
            OPCODE_LUI: return RV32I_INSTR_LUI;
            OPCODE_AUIPC: return RV32I_INSTR_AUIPC;
            OPCODE_I_OP: begin
                case (funct3)
                    RV_FUNCT3_ADD_SUB: return RV32I_INSTR_ADDI;
                    RV_FUNCT3_SLT: return RV32I_INSTR_SLTI;
                    RV_FUNCT3_SLTU: return RV32I_INSTR_SLTIU;
                    RV_FUNCT3_XOR: return RV32I_INSTR_XORI;
                    RV_FUNCT3_OR: return RV32I_INSTR_ORI;
                    RV_FUNCT3_AND: return RV32I_INSTR_ANDI;
                    RV_FUNCT3_SLL: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SLLI;
                    end
                    RV_FUNCT3_SRL_SRA: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SRLI;
                        if (funct7 == RV32I_FUNCT7_SUB_SRA)
                            return RV32I_INSTR_SRAI;
                    end
                endcase
            end
            OPCODE_R_OP: begin
                case (funct3)
                    RV_FUNCT3_ADD_SUB: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_ADD;
                        if (funct7 == RV32I_FUNCT7_SUB_SRA)
                            return RV32I_INSTR_SUB;
                    end
                    RV_FUNCT3_SLL: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SLL;
                    end
                    RV_FUNCT3_SLT: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SLT;
                    end
                    RV_FUNCT3_SLTU: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SLTU;
                    end
                    RV_FUNCT3_XOR: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_XOR;
                    end
                    RV_FUNCT3_SRL_SRA: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_SRL;
                        if (funct7 == RV32I_FUNCT7_SUB_SRA)
                            return RV32I_INSTR_SRA;
                    end
                    RV_FUNCT3_OR: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_OR;
                    end
                    RV_FUNCT3_AND: begin
                        if (funct7 == RV32I_FUNCT7_BASE)
                            return RV32I_INSTR_AND;
                    end
                endcase
            end
            OPCODE_BRANCH: begin
                case (funct3)
                    RV_FUNCT3_BEQ: return RV32I_INSTR_BEQ;
                    RV_FUNCT3_BNE: return RV32I_INSTR_BNE;
                    RV_FUNCT3_BLT: return RV32I_INSTR_BLT;
                    RV_FUNCT3_BGE: return RV32I_INSTR_BGE;
                    RV_FUNCT3_BLTU: return RV32I_INSTR_BLTU;
                    RV_FUNCT3_BGEU: return RV32I_INSTR_BGEU;
                endcase
            end
            OPCODE_JAL: return RV32I_INSTR_JAL;
            OPCODE_JALR: begin
                if (funct3 == RV_FUNCT3_ADD_SUB)
                    return RV32I_INSTR_JALR;
            end
            OPCODE_LOAD: begin
                case (funct3)
                    RV_FUNCT3_MEM_BYTE: return RV32I_INSTR_LB;
                    RV_FUNCT3_MEM_HALF: return RV32I_INSTR_LH;
                    RV_FUNCT3_MEM_WORD: return RV32I_INSTR_LW;
                    RV_FUNCT3_MEM_BYTE_U: return RV32I_INSTR_LBU;
                    RV_FUNCT3_MEM_HALF_U: return RV32I_INSTR_LHU;
                endcase
            end
            OPCODE_STORE: begin
                case (funct3)
                    RV_FUNCT3_MEM_BYTE: return RV32I_INSTR_SB;
                    RV_FUNCT3_MEM_HALF: return RV32I_INSTR_SH;
                    RV_FUNCT3_MEM_WORD: return RV32I_INSTR_SW;
                endcase
            end
            OPCODE_MISC_MEM: begin
                case (funct3)
                    RV_FUNCT3_FENCE:   return RV32I_INSTR_FENCE;
                    RV_FUNCT3_FENCE_I: return RV32I_INSTR_FENCE_I;
                endcase
            end
            OPCODE_SYSTEM: begin
                case (funct3)
                    RV_FUNCT3_CSRRW:  return RV32I_INSTR_CSRRW;
                    RV_FUNCT3_CSRRS:  return RV32I_INSTR_CSRRS;
                    RV_FUNCT3_CSRRC:  return RV32I_INSTR_CSRRC;
                    RV_FUNCT3_CSRRWI: return RV32I_INSTR_CSRRWI;
                    RV_FUNCT3_CSRRSI: return RV32I_INSTR_CSRRSI;
                    RV_FUNCT3_CSRRCI: return RV32I_INSTR_CSRRCI;
                    RV_FUNCT3_SYSTEM_PRIV: begin
                        if (instruction == RV_INSN_MRET)
                            return RV32I_INSTR_MRET;
                    end
                endcase
            end
        endcase
        return RV32I_INSTR_ILLEGAL;
    endfunction

    class rv_cpu_observation;
        logic    commit_valid;
        t_retire retire;
    endclass

    class rv_cpu_retire_event;
        int unsigned commit_index;
        t_retire     retire;
    endclass

    class rv_cpu_tb_config;
        bit active_agent;
        string program_path;

        function new();
            active_agent = 1'b1;
            program_path = "program.hex";
        endfunction
    endclass

    class rv_cpu_reference_model_hook;
        logic [RV_INSN_W-1:0] program_words [RV_CPU_TB_IMEM_WORDS];
        logic [RV_XLEN-1:0] csr_mtvec;
        logic [RV_XLEN-1:0] csr_mscratch;
        logic [RV_XLEN-1:0] csr_mepc;
        logic [RV_XLEN-1:0] csr_mcause;
        logic [RV_XLEN-1:0] csr_mtval;
        logic [RV_XLEN-1:0] csr_mcountinhibit;
        logic [RV_XLEN-1:0] registers [32];
        logic [7:0] data_memory [FROG_DMEM_SIZE_BYTES];
        logic [RV_XLEN-1:0] data_words [FROG_DMEM_SIZE_WORDS];
        logic [7:0] vga_text_memory [FROG_VGA_TEXT_SIZE_BYTES];
        logic [7:0] vga_font_memory [FROG_VGA_FONT_SIZE_BYTES];
        logic [RV_XLEN-1:0] mmio_hex [6];
        logic [RV_XLEN-1:0] mmio_ledr;
        logic [RV_XLEN-1:0] mmio_vga_text_color;
        logic [RV_ADDR_W-1:0] model_pc;
        int unsigned observed_commits;

        function new();
            reset();
        endfunction

        function void reset();
            model_pc = RV_RESET_PC;
            observed_commits = 0;
            for (int i = 0; i < 32; i++)
                registers[i] = '0;
            for (int i = 0; i < FROG_DMEM_SIZE_BYTES; i++)
                data_memory[i] = '0;
            for (int i = 0; i < FROG_VGA_TEXT_SIZE_BYTES; i++)
                vga_text_memory[i] = '0;
            for (int i = 0; i < FROG_VGA_FONT_SIZE_BYTES; i++)
                vga_font_memory[i] = '0;
            csr_mtvec = CSR_MTVEC_RESET;
            csr_mscratch = CSR_MSCRATCH_RESET;
            csr_mepc = '0;
            csr_mcause = '0;
            csr_mtval = '0;
            csr_mcountinhibit = CSR_MCOUNTINHIBIT_RESET;
            for (int i = 0; i < 6; i++)
                mmio_hex[i] = '0;
            mmio_ledr = '0;
            mmio_vga_text_color = FROG_VGA_TEXT_COLOR_RESET;
            for (int i = 0; i < RV_CPU_TB_IMEM_WORDS; i++)
                program_words[i] = RV_CPU_TB_NOP;
        endfunction

        function void load_program(string path);
            $readmemh(path, program_words);
        endfunction

        function void load_platform_images(
            input string dmem_path,
            input string text_path,
            input string font_path
        );
            for (int i = 0; i < FROG_DMEM_SIZE_WORDS; i++)
                data_words[i] = '0;
            for (int i = 0; i < FROG_VGA_TEXT_SIZE_BYTES; i++)
                vga_text_memory[i] = '0;
            for (int i = 0; i < FROG_VGA_FONT_SIZE_BYTES; i++)
                vga_font_memory[i] = '0;
            $readmemh(dmem_path, data_words);
            for (int i = 0; i < FROG_DMEM_SIZE_WORDS; i++) begin
                data_memory[i * 4] = data_words[i][7:0];
                data_memory[i * 4 + 1] = data_words[i][15:8];
                data_memory[i * 4 + 2] = data_words[i][23:16];
                data_memory[i * 4 + 3] = data_words[i][31:24];
            end
            $readmemh(text_path, vga_text_memory);
            $readmemh(font_path, vga_font_memory);
        endfunction

        function bit model_mmio_word_supported(logic [RV_ADDR_W-1:0] address);
            logic [31:0] offset;
            offset = address - FROG_MMIO_BASE_ADDR;
            if (address[1:0] != 2'b00)
                return 1'b0;
            if (offset inside {
                MMIO_HEX0_OFFSET, MMIO_HEX1_OFFSET, MMIO_HEX2_OFFSET,
                MMIO_HEX3_OFFSET, MMIO_HEX4_OFFSET, MMIO_HEX5_OFFSET,
                MMIO_LEDR_OFFSET, MMIO_VGA_TEXT_COLOR_OFFSET
            })
                return 1'b1;
            return 1'b0;
        endfunction

        function logic [RV_XLEN-1:0] model_mmio_read_word(
            logic [RV_ADDR_W-1:0] address
        );
            logic [31:0] offset;
            offset = address - FROG_MMIO_BASE_ADDR;
            case (offset)
                MMIO_HEX0_OFFSET: return mmio_hex[0];
                MMIO_HEX1_OFFSET: return mmio_hex[1];
                MMIO_HEX2_OFFSET: return mmio_hex[2];
                MMIO_HEX3_OFFSET: return mmio_hex[3];
                MMIO_HEX4_OFFSET: return mmio_hex[4];
                MMIO_HEX5_OFFSET: return mmio_hex[5];
                MMIO_LEDR_OFFSET: return mmio_ledr;
                MMIO_VGA_TEXT_COLOR_OFFSET: return mmio_vga_text_color;
                default: return '0;
            endcase
        endfunction

        function bit model_dynamic_mmio_word_supported(
            logic [RV_ADDR_W-1:0] address
        );
            logic [31:0] offset;
            offset = address - FROG_MMIO_BASE_ADDR;
            if (address[1:0] != 2'b00)
                return 1'b0;
            if (offset inside {
                MMIO_STATUS_OFFSET, MMIO_CONTROL_OFFSET,
                MMIO_RX_DATA_OFFSET, MMIO_TX_DATA_OFFSET,
                MMIO_SW_OFFSET, MMIO_KEY_OFFSET, MMIO_VGA_STATUS_OFFSET,
                MMIO_JOYSTICK_X_OFFSET, MMIO_JOYSTICK_Y_OFFSET, MMIO_JOYSTICK_STATUS_OFFSET
            })
                return 1'b1;
            return 1'b0;
        endfunction

        function void model_mmio_write_word(
            logic [RV_ADDR_W-1:0] address,
            logic [RV_XLEN-1:0] value
        );
            logic [31:0] offset;
            offset = address - FROG_MMIO_BASE_ADDR;
            case (offset)
                MMIO_HEX0_OFFSET: mmio_hex[0] = value & MMIO_HEX_WR_MASK;
                MMIO_HEX1_OFFSET: mmio_hex[1] = value & MMIO_HEX_WR_MASK;
                MMIO_HEX2_OFFSET: mmio_hex[2] = value & MMIO_HEX_WR_MASK;
                MMIO_HEX3_OFFSET: mmio_hex[3] = value & MMIO_HEX_WR_MASK;
                MMIO_HEX4_OFFSET: mmio_hex[4] = value & MMIO_HEX_WR_MASK;
                MMIO_HEX5_OFFSET: mmio_hex[5] = value & MMIO_HEX_WR_MASK;
                MMIO_LEDR_OFFSET: mmio_ledr = value & MMIO_LEDR_WR_MASK;
                MMIO_VGA_TEXT_COLOR_OFFSET:
                    mmio_vga_text_color = value & MMIO_VGA_TEXT_COLOR_WR_MASK;
                default: begin end
            endcase
        endfunction

        function logic [7:0] model_imem_byte(logic [RV_ADDR_W-1:0] address);
            logic [RV_INSN_W-1:0] word;
            word = program_words[(address - FROG_IMEM_BASE_ADDR) >> 2];
            return word >> (8 * address[1:0]);
        endfunction
        function bit model_ps2_mmio_word_supported(
            input logic [RV_ADDR_W-1:0] address
        );
            logic [31:0] offset;
            offset = address - FROG_MMIO_BASE_ADDR;
            if (address[1:0] != 2'b00)
                return 1'b0;
            return offset inside {
                MMIO_PS2_DATA_OFFSET, MMIO_PS2_STATUS_OFFSET,
                MMIO_PS2_CONTROL_OFFSET
            };
        endfunction

        function logic [7:0] model_storage_byte(
            input logic [RV_ADDR_W-1:0] address
        );
            case (mem_region_from_addr(address))
                MEM_REGION_DMEM: return data_memory[address - FROG_DMEM_BASE_ADDR];
                MEM_REGION_VGA_TEXT: return vga_text_memory[address - FROG_VGA_TEXT_BASE_ADDR];
                MEM_REGION_VGA_FONT: return vga_font_memory[address - FROG_VGA_FONT_BASE_ADDR];
                default: return '0;
            endcase
        endfunction

        function void model_storage_write(
            input logic [RV_ADDR_W-1:0] address,
            input logic [RV_XLEN-1:0] value,
            input logic [1:0] store_size
        );
            int unsigned offset;
            case (mem_region_from_addr(address))
                MEM_REGION_DMEM: begin
                    offset = address - FROG_DMEM_BASE_ADDR;
                    data_memory[offset] = value[7:0];
                    if (store_size >= 2'd2)
                        data_memory[offset + 1] = value[15:8];
                    if (store_size == 2'd3) begin
                        data_memory[offset + 2] = value[23:16];
                        data_memory[offset + 3] = value[31:24];
                    end
                end
                MEM_REGION_VGA_TEXT: begin
                    offset = address - FROG_VGA_TEXT_BASE_ADDR;
                    vga_text_memory[offset] = value[7:0];
                    if (store_size >= 2'd2)
                        vga_text_memory[offset + 1] = value[15:8];
                    if (store_size == 2'd3) begin
                        vga_text_memory[offset + 2] = value[23:16];
                        vga_text_memory[offset + 3] = value[31:24];
                    end
                end
                MEM_REGION_VGA_FONT: begin
                    offset = address - FROG_VGA_FONT_BASE_ADDR;
                    vga_font_memory[offset] = value[7:0];
                    if (store_size >= 2'd2)
                        vga_font_memory[offset + 1] = value[15:8];
                    if (store_size == 2'd3) begin
                        vga_font_memory[offset + 2] = value[23:16];
                        vga_font_memory[offset + 3] = value[31:24];
                    end
                end
                default: begin end
            endcase
        endfunction


        function automatic logic [31:0] sext12(logic [11:0] value);
            return {{20{value[11]}}, value};
        endfunction

        function automatic logic [31:0] branch_imm(logic [31:0] instruction);
            return {{19{instruction[31]}}, instruction[31], instruction[7],
                    instruction[30:25], instruction[11:8], 1'b0};
        endfunction
        function bit model_csr_read(logic [11:0] addr,
                                    output logic [31:0] value,
                                    output bit writable);
            writable = 1'b0;
            case (addr)
                CSR_MVENDORID: value = CSR_MVENDORID_VALUE;
                CSR_MARCHID: value = CSR_MARCHID_VALUE;
                CSR_MIMPID: value = CSR_MIMPID_VALUE;
                CSR_MHARTID: value = CSR_MHARTID_VALUE;
                CSR_MISA: value = CSR_MISA_VALUE;
                CSR_MTVEC: begin value = csr_mtvec; writable = 1'b1; end
                CSR_MCOUNTINHIBIT: begin
                    value = csr_mcountinhibit; writable = 1'b1;
                end
                CSR_MSCRATCH: begin value = csr_mscratch; writable = 1'b1; end
                CSR_MEPC: begin value = csr_mepc; writable = 1'b1; end
                CSR_MCAUSE: begin value = csr_mcause; writable = 1'b1; end
                CSR_MTVAL: begin value = csr_mtval; writable = 1'b1; end
                default: begin value = '0; return 1'b0; end
            endcase
            return 1'b1;
        endfunction

        function void model_csr_write(logic [11:0] addr, logic [31:0] value);
            case (addr)
                CSR_MTVEC: csr_mtvec = {value[31:2], 2'b00};
                CSR_MCOUNTINHIBIT:
                    csr_mcountinhibit = value & CSR_MCOUNTINHIBIT_WR_MASK;
                CSR_MSCRATCH: csr_mscratch = value;
                CSR_MEPC: csr_mepc = {value[31:2], 2'b00};
                CSR_MCAUSE: csr_mcause = value;
                CSR_MTVAL: csr_mtval = value;
                default: begin end
            endcase
        endfunction

        function automatic bit is_csr_instruction(
            t_rv32i_instruction instruction_kind);
            return instruction_kind inside {
                RV32I_INSTR_CSRRW, RV32I_INSTR_CSRRS, RV32I_INSTR_CSRRC,
                RV32I_INSTR_CSRRWI, RV32I_INSTR_CSRRSI, RV32I_INSTR_CSRRCI
            };
        endfunction

        function automatic t_csr_op model_csr_op(
            t_rv32i_instruction instruction_kind);
            case (instruction_kind)
                RV32I_INSTR_CSRRW, RV32I_INSTR_CSRRWI: return CSR_OP_WRITE;
                RV32I_INSTR_CSRRS, RV32I_INSTR_CSRRSI: return CSR_OP_SET;
                RV32I_INSTR_CSRRC, RV32I_INSTR_CSRRCI: return CSR_OP_CLEAR;
                default: return CSR_OP_NONE;
            endcase
        endfunction

        function automatic logic [31:0] jal_imm(logic [31:0] instruction);
            return {{11{instruction[31]}}, instruction[31], instruction[19:12],
                    instruction[20], instruction[30:21], 1'b0};
        endfunction

        function automatic string instruction_name(
            t_rv32i_instruction instruction_kind);
            case (instruction_kind)
                RV32I_INSTR_ILLEGAL: return "ILLEGAL";
                RV32I_INSTR_LUI: return "LUI";
                RV32I_INSTR_AUIPC: return "AUIPC";
                RV32I_INSTR_ADDI: return "ADDI";
                RV32I_INSTR_SLTI: return "SLTI";
                RV32I_INSTR_SLTIU: return "SLTIU";
                RV32I_INSTR_XORI: return "XORI";
                RV32I_INSTR_ORI: return "ORI";
                RV32I_INSTR_ANDI: return "ANDI";
                RV32I_INSTR_SLLI: return "SLLI";
                RV32I_INSTR_SRLI: return "SRLI";
                RV32I_INSTR_SRAI: return "SRAI";
                RV32I_INSTR_ADD: return "ADD";
                RV32I_INSTR_SUB: return "SUB";
                RV32I_INSTR_SLL: return "SLL";
                RV32I_INSTR_SLT: return "SLT";
                RV32I_INSTR_SLTU: return "SLTU";
                RV32I_INSTR_XOR: return "XOR";
                RV32I_INSTR_SRL: return "SRL";
                RV32I_INSTR_SRA: return "SRA";
                RV32I_INSTR_OR: return "OR";
                RV32I_INSTR_AND: return "AND";
                RV32I_INSTR_BEQ: return "BEQ";
                RV32I_INSTR_BNE: return "BNE";
                RV32I_INSTR_BLT: return "BLT";
                RV32I_INSTR_BGE: return "BGE";
                RV32I_INSTR_BLTU: return "BLTU";
                RV32I_INSTR_BGEU: return "BGEU";
                RV32I_INSTR_JAL: return "JAL";
                RV32I_INSTR_JALR: return "JALR";
                RV32I_INSTR_LB: return "LB";
                RV32I_INSTR_LH: return "LH";
                RV32I_INSTR_LW: return "LW";
                RV32I_INSTR_LBU: return "LBU";
                RV32I_INSTR_LHU: return "LHU";
                RV32I_INSTR_SB: return "SB";
                RV32I_INSTR_SH: return "SH";
                RV32I_INSTR_SW: return "SW";
                RV32I_INSTR_CSRRW: return "CSRRW";
                RV32I_INSTR_CSRRS: return "CSRRS";
                RV32I_INSTR_CSRRC: return "CSRRC";
                RV32I_INSTR_CSRRWI: return "CSRRWI";
                RV32I_INSTR_CSRRSI: return "CSRRSI";
                RV32I_INSTR_CSRRCI: return "CSRRCI";
                RV32I_INSTR_MRET: return "MRET";
                RV32I_INSTR_FENCE: return "FENCE";
                RV32I_INSTR_FENCE_I: return "FENCE.I";
                default: return "UNKNOWN";
            endcase
        endfunction

        function automatic string category_for(t_rv32i_instruction instruction_kind);
            case (instruction_kind)
                RV32I_INSTR_BEQ, RV32I_INSTR_BNE, RV32I_INSTR_BLT,
                RV32I_INSTR_BGE, RV32I_INSTR_BLTU, RV32I_INSTR_BGEU:
                    return "branch";
                RV32I_INSTR_JAL, RV32I_INSTR_JALR: return "jump";
                RV32I_INSTR_LB, RV32I_INSTR_LH, RV32I_INSTR_LW,
                RV32I_INSTR_LBU, RV32I_INSTR_LHU, RV32I_INSTR_SB,
                RV32I_INSTR_SH, RV32I_INSTR_SW: return "load_store";
                RV32I_INSTR_FENCE, RV32I_INSTR_FENCE_I: return "fence";
                RV32I_INSTR_ILLEGAL: return "illegal";
                default: return "arith";
            endcase
        endfunction

        function bit predict_commit(rv_cpu_retire_event retire_event,
                                    output t_rv_cpu_expect expected);
            logic [31:0] instruction;
            logic [31:0] next_pc;
            logic [31:0] rs1_data;
            logic [31:0] rs2_data;
            logic [31:0] result;
            logic [31:0] address;
            logic [31:0] store_imm;
            logic [4:0] rs1;
            logic [4:0] rs2;
            logic [4:0] rd;
            t_rv32i_instruction decoded_instruction;
            bit supported;
            bit branch_taken;
            bit store_pending;
            bit store_is_mmio;
            logic [11:0] csr_addr;
            logic [31:0] csr_old;
            logic [31:0] csr_source;
            logic [31:0] csr_new;
            t_csr_op csr_op;
            bit csr_implemented;
            bit csr_writable;
            bit csr_write;
            bit csr_trap;
            bit synchronous_exception;
            logic [31:0] exception_cause;
            logic [31:0] exception_value;
            logic [1:0] store_size;

            expected = '{default: '0};
            instruction = program_words[model_pc[RV_ADDR_W-1:2]];
            decoded_instruction = decode_instruction(instruction);

            rs1 = instruction[19:15];
            rs2 = instruction[24:20];
            rd = instruction[11:7];
            rs1_data = registers[rs1];
            rs2_data = registers[rs2];
            next_pc = model_pc + 4;
            result = '0;
            address = '0;
            store_imm = {{20{instruction[31]}}, instruction[31:25], instruction[11:7]};
            supported = 1'b1;
            branch_taken = 1'b0;
            store_pending = 1'b0;
            store_is_mmio = 1'b0;
            csr_addr = instruction[31:20];
            csr_old = '0;
            csr_source = '0;
            csr_new = '0;
            csr_op = CSR_OP_NONE;
            csr_implemented = 1'b0;
            csr_writable = 1'b0;
            csr_write = 1'b0;
            csr_trap = 1'b0;
            synchronous_exception = 1'b0;
            exception_cause = '0;
            exception_value = '0;
            store_size = '0;

            expected.instruction_kind = instruction_name(decoded_instruction);
            expected.category = category_for(decoded_instruction);
            expected.pc = model_pc;
            expected.instruction = instruction;

            case (decoded_instruction)
                RV32I_INSTR_LUI: result = {instruction[31:12], 12'b0};
                RV32I_INSTR_AUIPC: result = model_pc + {instruction[31:12], 12'b0};
                RV32I_INSTR_ADDI: result = rs1_data + sext12(instruction[31:20]);
                RV32I_INSTR_SLTI: result = $signed(rs1_data) <
                                                 $signed(sext12(instruction[31:20]));
                RV32I_INSTR_SLTIU: result = rs1_data < sext12(instruction[31:20]);
                RV32I_INSTR_XORI: result = rs1_data ^ sext12(instruction[31:20]);
                RV32I_INSTR_ORI: result = rs1_data | sext12(instruction[31:20]);
                RV32I_INSTR_ANDI: result = rs1_data & sext12(instruction[31:20]);
                RV32I_INSTR_SLLI: result = rs1_data << instruction[24:20];
                RV32I_INSTR_SRLI: result = rs1_data >> instruction[24:20];
                RV32I_INSTR_SRAI: result = $signed(rs1_data) >>> instruction[24:20];
                RV32I_INSTR_ADD: result = rs1_data + rs2_data;
                RV32I_INSTR_SUB: result = rs1_data - rs2_data;
                RV32I_INSTR_SLL: result = rs1_data << rs2_data[4:0];
                RV32I_INSTR_SLT: result = $signed(rs1_data) < $signed(rs2_data);
                RV32I_INSTR_SLTU: result = rs1_data < rs2_data;
                RV32I_INSTR_XOR: result = rs1_data ^ rs2_data;
                RV32I_INSTR_SRL: result = rs1_data >> rs2_data[4:0];
                RV32I_INSTR_SRA: result = $signed(rs1_data) >>> rs2_data[4:0];
                RV32I_INSTR_OR: result = rs1_data | rs2_data;
                RV32I_INSTR_AND: result = rs1_data & rs2_data;
                RV32I_INSTR_BEQ, RV32I_INSTR_BNE, RV32I_INSTR_BLT,
                RV32I_INSTR_BGE, RV32I_INSTR_BLTU, RV32I_INSTR_BGEU: begin
                    case (decoded_instruction)
                        RV32I_INSTR_BEQ: branch_taken = rs1_data == rs2_data;
                        RV32I_INSTR_BNE: branch_taken = rs1_data != rs2_data;
                        RV32I_INSTR_BLT: branch_taken = $signed(rs1_data) < $signed(rs2_data);
                        RV32I_INSTR_BGE: branch_taken = $signed(rs1_data) >= $signed(rs2_data);
                        RV32I_INSTR_BLTU: branch_taken = rs1_data < rs2_data;
                        RV32I_INSTR_BGEU: branch_taken = rs1_data >= rs2_data;
                    endcase
                    if (branch_taken)
                        next_pc = model_pc + branch_imm(instruction);
                end
                RV32I_INSTR_JAL: begin
                    result = model_pc + 4;
                    next_pc = model_pc + jal_imm(instruction);
                end
                RV32I_INSTR_JALR: begin
                    result = model_pc + 4;
                    next_pc = (rs1_data + sext12(instruction[31:20])) & 32'hffff_fffe;
                end
                RV32I_INSTR_SB, RV32I_INSTR_SH, RV32I_INSTR_SW: begin
                    address = rs1_data + store_imm;
                    expected.mem_valid = 1'b1;
                    expected.mem_write = 1'b1;
                    expected.mem_addr = address;
                    expected.mem_wdata = rs2_data;
                    if (mem_region_from_addr(address) inside {
                        MEM_REGION_DMEM, MEM_REGION_VGA_TEXT,
                        MEM_REGION_VGA_FONT
                    }) begin
                    end else if (decoded_instruction == RV32I_INSTR_SW &&
                                 (model_mmio_word_supported(address) ||
                                  model_dynamic_mmio_word_supported(address) ||
                                  model_ps2_mmio_word_supported(address))) begin
                        store_is_mmio = 1'b1;
                    end else begin
                        supported = 1'b0;
                    end
                    case (decoded_instruction)
                        RV32I_INSTR_SB: begin
                            expected.mem_byte_en = MEM_BYTE_EN_BYTE;
                            store_pending = 1'b1;
                            store_size = 2'd1;
                        end
                        RV32I_INSTR_SH: begin
                            expected.mem_byte_en = MEM_BYTE_EN_HALF;
                            store_pending = 1'b1;
                            store_size = 2'd2;
                        end
                        RV32I_INSTR_SW: begin
                            expected.mem_byte_en = MEM_BYTE_EN_WORD;
                            store_pending = 1'b1;
                            store_size = 2'd3;
                        end
                    endcase
                end
                RV32I_INSTR_LB, RV32I_INSTR_LH, RV32I_INSTR_LW,
                RV32I_INSTR_LBU, RV32I_INSTR_LHU: begin
                    address = rs1_data + sext12(instruction[31:20]);
                    expected.mem_valid = 1'b1;
                    expected.mem_addr = address;
                    if (mem_region_from_addr(address) inside {
                        MEM_REGION_DMEM, MEM_REGION_VGA_TEXT,
                        MEM_REGION_VGA_FONT
                    }) begin
                        case (decoded_instruction)
                            RV32I_INSTR_LB: begin
                                result = {{24{model_storage_byte(address)[7]}},
                                          model_storage_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_BYTE;
                            end
                            RV32I_INSTR_LH: begin
                                result = {{16{model_storage_byte(address + 1)[7]}},
                                          model_storage_byte(address + 1),
                                          model_storage_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_HALF;
                            end
                            RV32I_INSTR_LW: begin
                                result = {model_storage_byte(address + 3),
                                          model_storage_byte(address + 2),
                                          model_storage_byte(address + 1),
                                          model_storage_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_WORD;
                            end
                            RV32I_INSTR_LBU: begin
                                result = {24'b0, model_storage_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_BYTE;
                            end
                            RV32I_INSTR_LHU: begin
                                result = {16'b0, model_storage_byte(address + 1),
                                         model_storage_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_HALF;
                            end
                        endcase
                    end else if (address >= FROG_IMEM_BASE_ADDR &&
                                 address < FROG_IMEM_BASE_ADDR + FROG_IMEM_SIZE_BYTES) begin
                        case (decoded_instruction)
                            RV32I_INSTR_LB: begin
                                result = {{24{model_imem_byte(address)[7]}},
                                          model_imem_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_BYTE;
                            end
                            RV32I_INSTR_LH: begin
                                result = {{16{model_imem_byte(address + 1)[7]}},
                                          model_imem_byte(address + 1),
                                          model_imem_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_HALF;
                            end
                            RV32I_INSTR_LW: begin
                                result = {model_imem_byte(address + 3),
                                          model_imem_byte(address + 2),
                                          model_imem_byte(address + 1),
                                          model_imem_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_WORD;
                            end
                            RV32I_INSTR_LBU: begin
                                result = {24'b0, model_imem_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_BYTE;
                            end
                            RV32I_INSTR_LHU: begin
                                result = {16'b0, model_imem_byte(address + 1),
                                         model_imem_byte(address)};
                                expected.mem_byte_en = MEM_BYTE_EN_HALF;
                            end
                        endcase
                    end else if (decoded_instruction == RV32I_INSTR_LW &&
                                 model_mmio_word_supported(address)) begin
                        result = model_mmio_read_word(address);
                        expected.mem_byte_en = MEM_BYTE_EN_WORD;
                    end else if (decoded_instruction == RV32I_INSTR_LW &&
                                 (model_dynamic_mmio_word_supported(address) ||
                                  model_ps2_mmio_word_supported(address))) begin
                        result = retire_event.retire.mem_rdata;
                        expected.mem_byte_en = MEM_BYTE_EN_WORD;
                    end else begin
                        supported = 1'b0;
                    end
                    expected.mem_rdata = result;
                end
                RV32I_INSTR_CSRRW, RV32I_INSTR_CSRRS,
                RV32I_INSTR_CSRRC, RV32I_INSTR_CSRRWI,
                RV32I_INSTR_CSRRSI, RV32I_INSTR_CSRRCI: begin
                    expected.category = "csr";
                    expected.csr_valid = 1'b1;
                    expected.csr_addr = csr_addr;
                    csr_op = model_csr_op(decoded_instruction);
                    csr_source = decoded_instruction inside {
                        RV32I_INSTR_CSRRWI, RV32I_INSTR_CSRRSI,
                        RV32I_INSTR_CSRRCI
                    } ? {27'b0, rs1} : rs1_data;
                    csr_write = (csr_op == CSR_OP_WRITE) ||
                        ((csr_op inside {CSR_OP_SET, CSR_OP_CLEAR}) &&
                         (rs1 != RV_REG_ZERO));
                    csr_implemented = model_csr_read(csr_addr, csr_old,
                                                     csr_writable);
                    csr_trap = !csr_implemented || (csr_write && !csr_writable);
                    if (!csr_trap) begin
                        case (csr_op)
                            CSR_OP_WRITE: csr_new = csr_source;
                            CSR_OP_SET: csr_new = csr_old | csr_source;
                            CSR_OP_CLEAR: csr_new = csr_old & ~csr_source;
                            default: csr_new = csr_old;
                        endcase
                        expected.csr_write = csr_write;
                        expected.csr_rdata = csr_old;
                        if (csr_write)
                            expected.csr_wdata = csr_new;
                        result = csr_old;
                        if (csr_write)
                            model_csr_write(csr_addr, csr_new);
                    end
                end
                RV32I_INSTR_MRET: begin
                    expected.category = "mret";
                    next_pc = csr_mepc;
                end
                RV32I_INSTR_FENCE, RV32I_INSTR_FENCE_I: begin
                    expected.category = "fence";
                end
                default: supported = 1'b0;
            endcase
            if ((decoded_instruction inside {
                    RV32I_INSTR_BEQ, RV32I_INSTR_BNE, RV32I_INSTR_BLT,
                    RV32I_INSTR_BGE, RV32I_INSTR_BLTU, RV32I_INSTR_BGEU,
                    RV32I_INSTR_JAL, RV32I_INSTR_JALR
                }) && (next_pc[1:0] != 2'b00)) begin
                synchronous_exception = 1'b1;
                exception_cause = CSR_MCAUSE_INSTRUCTION_ADDR_MISALIGNED;
                exception_value = next_pc;
            end else if ((decoded_instruction inside {
                    RV32I_INSTR_LH, RV32I_INSTR_LHU
                }) && address[0]) begin
                synchronous_exception = 1'b1;
                exception_cause = CSR_MCAUSE_LOAD_ADDR_MISALIGNED;
                exception_value = address;
            end else if ((decoded_instruction == RV32I_INSTR_LW) &&
                         (address[1:0] != 2'b00)) begin
                synchronous_exception = 1'b1;
                exception_cause = CSR_MCAUSE_LOAD_ADDR_MISALIGNED;
                exception_value = address;
            end else if ((decoded_instruction == RV32I_INSTR_SH) && address[0]) begin
                synchronous_exception = 1'b1;
                exception_cause = CSR_MCAUSE_STORE_ADDR_MISALIGNED;
                exception_value = address;
            end else if ((decoded_instruction == RV32I_INSTR_SW) &&
                         (address[1:0] != 2'b00)) begin
                synchronous_exception = 1'b1;
                exception_cause = CSR_MCAUSE_STORE_ADDR_MISALIGNED;
                exception_value = address;
            end

            if (decoded_instruction == RV32I_INSTR_ILLEGAL || csr_trap ||
                synchronous_exception) begin
                expected.category = "trap";
                expected.trap = 1'b1;
                expected.trap_cause = synchronous_exception
                    ? exception_cause : CSR_MCAUSE_ILLEGAL_INSTRUCTION;
                expected.mem_valid = 1'b0;
                expected.mem_write = 1'b0;
                expected.mem_addr = '0;
                expected.mem_wdata = '0;
                expected.mem_rdata = '0;
                expected.mem_byte_en = '0;
                store_pending = 1'b0;
                csr_mepc = {model_pc[31:2], 2'b00};
                csr_mcause = expected.trap_cause;
                csr_mtval = synchronous_exception ? exception_value : instruction;
                next_pc = csr_mtvec;
                supported = 1'b1;
            end

            if (!supported)
                return 1'b0;

            if (!expected.trap && decoded_instruction inside {
                RV32I_INSTR_LUI, RV32I_INSTR_AUIPC,
                RV32I_INSTR_ADDI, RV32I_INSTR_SLTI, RV32I_INSTR_SLTIU,
                RV32I_INSTR_XORI, RV32I_INSTR_ORI, RV32I_INSTR_ANDI,
                RV32I_INSTR_SLLI, RV32I_INSTR_SRLI, RV32I_INSTR_SRAI,
                RV32I_INSTR_ADD, RV32I_INSTR_SUB, RV32I_INSTR_SLL,
                RV32I_INSTR_SLT, RV32I_INSTR_SLTU, RV32I_INSTR_XOR,
                RV32I_INSTR_SRL, RV32I_INSTR_SRA, RV32I_INSTR_OR,
                RV32I_INSTR_AND, RV32I_INSTR_JAL, RV32I_INSTR_JALR,
                RV32I_INSTR_LB, RV32I_INSTR_LH, RV32I_INSTR_LW,
                RV32I_INSTR_LBU, RV32I_INSTR_LHU,
                RV32I_INSTR_CSRRW, RV32I_INSTR_CSRRS, RV32I_INSTR_CSRRC,
                RV32I_INSTR_CSRRWI, RV32I_INSTR_CSRRSI, RV32I_INSTR_CSRRCI
            }) begin
                expected.rf_write_en = rd != 0;
                expected.rf_rd = rd;
                expected.rf_data = result;
                if (rd != 0)
                    registers[rd] = result;
            end

            if (store_pending) begin
                if (store_is_mmio) begin
                    if (model_mmio_word_supported(address))
                        model_mmio_write_word(address, rs2_data);
                end else begin
                    model_storage_write(address, rs2_data, store_size);
                end
            end

            registers[0] = '0;
            model_pc = next_pc;
            observed_commits++;
            return 1'b1;
        endfunction

        function void seed_illegal_encoding_test(logic [31:0] instruction);
            reset();
            model_pc = RV_RESET_PC;
            observed_commits = 7;
            registers[2] = 32'h1234_5678;
            registers[3] = 32'h0102_0304;
            for (int i = 0; i < FROG_DMEM_SIZE_BYTES; i++)
                data_memory[i] = 8'ha5;
            program_words[0] = instruction;
        endfunction

        function bit illegal_test_state_unchanged();
            bit unchanged = (model_pc == RV_RESET_PC) && (observed_commits == 7);
            for (int i = 0; i < 32; i++) begin
                logic [31:0] expected_register = '0;
                if (i == 2)
                    expected_register = 32'h1234_5678;
                else if (i == 3)
                    expected_register = 32'h0102_0304;
                if (registers[i] !== expected_register)
                    unchanged = 1'b0;
            end
            for (int i = 0; i < FROG_DMEM_SIZE_BYTES; i++) begin
                if (data_memory[i] !== 8'ha5)
                    unchanged = 1'b0;
            end
            return unchanged;
        endfunction

        function bit check_unsupported_encoding(logic [31:0] instruction,
                                                string test_name);
            t_rv32i_instruction decoded_instruction;
            decoded_instruction = decode_instruction(instruction);
            if (decoded_instruction != RV32I_INSTR_ILLEGAL) begin
                $display("FAIL category=decoder-legality case=%s decoded=%0d",
                         test_name, decoded_instruction);
                return 1'b0;
            end
            $display("DECODER-LEGALITY PASS case=%s instruction=0x%08x decoded=ILLEGAL",
                     test_name, instruction);
            return 1'b1;
        endfunction

        function bit check_legal_decode(logic [31:0] instruction,
                                        t_rv32i_instruction expected_instruction,
                                        string test_name);
            t_rv32i_instruction actual_instruction = decode_instruction(instruction);
            if (actual_instruction != expected_instruction) begin
                $display("FAIL category=enum-decode case=%s instruction=0x%08x expected=%0d actual=%0d",
                         test_name, instruction, expected_instruction, actual_instruction);
                return 1'b0;
            end
            $display("ENUM-DECODE PASS case=%s instruction=0x%08x enum=%0d",
                     test_name, instruction, actual_instruction);
            return 1'b1;
        endfunction

        function bit run_illegal_encoding_tests();
            bit passed = 1'b1;
            passed &= check_legal_decode(
                {RV32I_FUNCT7_BASE, 5'd3, 5'd2, RV_FUNCT3_ADD_SUB, 5'd1, OPCODE_R_OP},
                RV32I_INSTR_ADD, "add");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_SUB_SRA, 5'd3, 5'd2, RV_FUNCT3_ADD_SUB, 5'd1, OPCODE_R_OP},
                RV32I_INSTR_SUB, "sub");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_BASE, 5'd3, 5'd2, RV_FUNCT3_SRL_SRA, 5'd1, OPCODE_R_OP},
                RV32I_INSTR_SRL, "srl");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_SUB_SRA, 5'd3, 5'd2, RV_FUNCT3_SRL_SRA, 5'd1, OPCODE_R_OP},
                RV32I_INSTR_SRA, "sra");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_BASE, 5'd4, 5'd2, RV_FUNCT3_SLL, 5'd1, OPCODE_I_OP},
                RV32I_INSTR_SLLI, "slli");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_BASE, 5'd4, 5'd2, RV_FUNCT3_SRL_SRA, 5'd1, OPCODE_I_OP},
                RV32I_INSTR_SRLI, "srli");
            passed &= check_legal_decode(
                {RV32I_FUNCT7_SUB_SRA, 5'd4, 5'd2, RV_FUNCT3_SRL_SRA, 5'd1, OPCODE_I_OP},
                RV32I_INSTR_SRAI, "srai");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRW, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRW, "csrrw");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRS, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRS, "csrrs");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRC, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRC, "csrrc");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRWI, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRWI, "csrrwi");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRSI, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRSI, "csrrsi");
            passed &= check_legal_decode(
                {CSR_MSCRATCH, 5'd2, RV_FUNCT3_CSRRCI, 5'd1, OPCODE_SYSTEM},
                RV32I_INSTR_CSRRCI, "csrrci");
            passed &= check_legal_decode(
                32'h0ff0_000f, RV32I_INSTR_FENCE, "fence");
            passed &= check_legal_decode(
                RV_INSN_FENCE_I, RV32I_INSTR_FENCE_I, "fence.i");
            passed &= check_legal_decode(
                32'h0ff0_008f, RV32I_INSTR_FENCE, "fence-rd-ignored");
            passed &= check_legal_decode(
                32'h0ff0_800f, RV32I_INSTR_FENCE, "fence-rs1-ignored");
            passed &= check_legal_decode(
                32'h1ff0_000f, RV32I_INSTR_FENCE, "fence-fm-reserved-as-fence");
            passed &= check_legal_decode(
                32'h0010_100f, RV32I_INSTR_FENCE_I, "fence.i-fields-ignored");
            passed &= check_unsupported_encoding(
                32'h0000_200f, "misc-mem-funct3-reserved");
            passed &= check_unsupported_encoding(
                {RV32I_FUNCT7_M_EXTENSION, 5'd3, 5'd2, RV_FUNCT3_ADD_SUB,
                 5'd1, OPCODE_R_OP}, "m-extension");
            passed &= check_unsupported_encoding(
                {7'b0010000, 5'd3, 5'd2, RV_FUNCT3_OR, 5'd1, OPCODE_R_OP},
                "invalid-r-funct7");
            passed &= check_unsupported_encoding(
                {RV32I_FUNCT7_M_EXTENSION, 5'd4, 5'd2, RV_FUNCT3_SLL,
                 5'd1, OPCODE_I_OP}, "invalid-shift-upper");
            passed &= check_unsupported_encoding(
                {12'h004, 5'd2, RV_FUNCT3_SLL, 5'd1, OPCODE_JALR},
                "invalid-jalr-funct3");
            reset();
            return passed;
        endfunction

        virtual function bit predicts_architecture();
            return 1'b1;
        endfunction
    endclass

    class rv_cpu_bfm;
        virtual rv_cpu_tb_if vif;
        logic [RV_INSN_W-1:0] program_words [RV_CPU_TB_IMEM_WORDS];

        function new(virtual rv_cpu_tb_if vif);
            this.vif = vif;
        endfunction

        task initialize();
            vif.run_phase     = 1'b0;
            vif.debug_pc_rst  = 1'b0;
            vif.host_mem_req = '0;
            vif.rst           = 1'b1;
        endtask

        task load_program(string path);
            int unsigned load_words;

            load_words = RV_CPU_TB_DEFAULT_LOAD_WORDS;
            void'($value$plusargs("IMEM_LOADED_WORDS=%d", load_words));
            if (load_words == 0 || load_words > RV_CPU_TB_IMEM_WORDS)
                $fatal(1, "IMEM load length %0d exceeds capacity %0d",
                       load_words, RV_CPU_TB_IMEM_WORDS);

            for (int i = 0; i < RV_CPU_TB_IMEM_WORDS; i++)
                program_words[i] = RV_CPU_TB_NOP;
            $readmemh(path, program_words);

            repeat (4) @(posedge vif.clk);
            vif.rst = 1'b0;
            @(posedge vif.clk);

            for (int i = 0; i < load_words; i++) begin
                vif.host_mem_req.cmd     = MEM_CMD_WRITE;
                vif.host_mem_req.address = FROG_IMEM_BASE_ADDR + (i * 4);
                vif.host_mem_req.wr_data = program_words[i];
                vif.host_mem_req.byte_en = MEM_BYTE_EN_WORD;
                @(posedge vif.clk);
            end
            vif.host_mem_req = '0;
            @(posedge vif.clk);
        endtask

        task start_cpu();
            vif.run_phase = 1'b1;
        endtask
    endclass

    class rv_cpu_driver;
        rv_cpu_bfm bfm;

        function new(rv_cpu_bfm bfm);
            this.bfm = bfm;
        endfunction

        task run_smoke(string program_path);
            bfm.initialize();
            bfm.load_program(program_path);
            bfm.start_cpu();
        endtask
    endclass

    class rv_cpu_monitor;
        virtual rv_cpu_tb_if vif;
        mailbox observations;
        int unsigned load_use_stall_cycles;
        int unsigned reset_retire_violations;
        int unsigned debug_hold_retire_violations;

        function new(virtual rv_cpu_tb_if vif, mailbox observations);
            this.vif = vif;
            this.observations = observations;
            load_use_stall_cycles = 0;
            reset_retire_violations = 0;
            debug_hold_retire_violations = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_observation observation = new();
                @(posedge vif.clk);
                observation.commit_valid = !vif.rst && vif.retire_valid_Q104H;
                observation.retire = vif.retire_Q104H;
                observations.put(observation);
                if (!vif.rst && vif.load_use_hazard_Q102H)
                    load_use_stall_cycles++;
                if (vif.rst && vif.retire_valid_Q104H)
                    reset_retire_violations++;
                if (!vif.rst && !vif.run_phase && vif.retire_valid_Q104H)
                    debug_hold_retire_violations++;
            end
        endtask
    endclass

    class rv_cpu_retirement_tracker;
        mailbox observations;
        mailbox committed_events;
        int unsigned committed_count;

        function new(mailbox observations, mailbox committed_events);
            this.observations = observations;
            this.committed_events = committed_events;
            committed_count = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_observation observation;
                observations.get(observation);
                if (observation.commit_valid) begin
                    rv_cpu_retire_event retire_event = new();
                    retire_event.commit_index = committed_count;
                    retire_event.retire = observation.retire;
                    committed_count++;
                    committed_events.put(retire_event);
                end
            end
        endtask
    endclass

    class rv_cpu_scoreboard;
        mailbox committed_events;
        rv_cpu_reference_model_hook reference_model;
        int unsigned checked_count;
        int unsigned drain_retires;
        int unsigned error_count;
        bit expected_complete;

        function new(mailbox committed_events, rv_cpu_reference_model_hook reference_model);
            this.committed_events = committed_events;
            this.reference_model = reference_model;
            checked_count = 0;
            drain_retires = 0;
            error_count = 0;
            expected_complete = 1'b0;
        endfunction

        function bit compare_field(string category, string name, int index,
                                   logic [31:0] actual, logic [31:0] expected_value,
                                   bit record_error);
            if (actual !== expected_value) begin
                if (record_error) begin
                    error_count++;
                    $display("FAIL category=%s retire[%0d] %-12s expected 0x%08x actual 0x%08x",
                             category, index, name, expected_value, actual);
                end else begin
                    $display("EXPECTED-MISMATCH category=%s retire[%0d] %-12s expected 0x%08x actual 0x%08x",
                             category, index, name, expected_value, actual);
                end
                return 1'b0;
            end
            return 1'b1;
        endfunction

        function void check_field(string category, string name, int index,
                                  logic [31:0] actual, logic [31:0] expected_value);
            void'(compare_field(category, name, index, actual, expected_value, 1'b1));
        endfunction

        task run();
            forever begin
                rv_cpu_retire_event retire_event;
                t_rv_cpu_expect expected;
                bit supported;
                committed_events.get(retire_event);
                supported = reference_model.predict_commit(retire_event, expected);
                if (!supported) begin
                    error_count++;
                    $display("FAIL category=model retire[%0d] kind=%s unsupported instruction 0x%08x at pc 0x%08x next_debug_surface=retire-model-decode",
                             retire_event.commit_index, expected.instruction_kind,
                             expected.instruction, expected.pc);
                end else begin
                    check_event(retire_event, expected);
                end
                if (checked_count >= RV_CPU_TB_EXPECTED_RETIRES)
                    drain_retires++;
                checked_count++;
                if (checked_count == RV_CPU_TB_EXPECTED_RETIRES)
                    expected_complete = 1'b1;
            end
        endtask

        function void check_event(rv_cpu_retire_event retire_event, t_rv_cpu_expect item);
            int index = retire_event.commit_index;
            int errors_before = error_count;
            check_field(item.category, "pc", index, retire_event.retire.pc, item.pc);
            check_field(item.category, "instruction", index,
                        retire_event.retire.instruction, item.instruction);
            check_field(item.category, "rf_write_en", index,
                        {31'b0, retire_event.retire.rf_write_en}, {31'b0, item.rf_write_en});
            check_field(item.category, "rf_rd", index,
                        {27'b0, retire_event.retire.rf_rd}, {27'b0, item.rf_rd});
            if (item.rf_write_en)
                check_field(item.category, "rf_data", index, retire_event.retire.rf_data,
                            item.rf_data);
            check_field(item.category, "mem_valid", index,
                        {31'b0, retire_event.retire.mem_valid}, {31'b0, item.mem_valid});
            check_field(item.category, "mem_write", index,
                        {31'b0, retire_event.retire.mem_write}, {31'b0, item.mem_write});
            check_field(item.category, "mem_addr", index, retire_event.retire.mem_addr,
                        item.mem_addr);
            check_field(item.category, "mem_wdata", index, retire_event.retire.mem_wdata,
                        item.mem_wdata);
            check_field(item.category, "mem_rdata", index, retire_event.retire.mem_rdata,
                        item.mem_rdata);
            check_field(item.category, "mem_byte_en", index,
                        {28'b0, retire_event.retire.mem_byte_en}, {28'b0, item.mem_byte_en});
            check_field(item.category, "trap", index,
                        {31'b0, retire_event.retire.trap}, {31'b0, item.trap});
            check_field(item.category, "trap_cause", index,
                        retire_event.retire.trap_cause, item.trap_cause);
            check_field(item.category, "csr_valid", index,
                        {31'b0, retire_event.retire.csr_valid}, {31'b0, item.csr_valid});
            check_field(item.category, "csr_write", index,
                        {31'b0, retire_event.retire.csr_write}, {31'b0, item.csr_write});
            check_field(item.category, "csr_addr", index,
                        {20'b0, retire_event.retire.csr_addr}, {20'b0, item.csr_addr});
            check_field(item.category, "csr_rdata", index,
                        retire_event.retire.csr_rdata, item.csr_rdata);
            check_field(item.category, "csr_wdata", index,
                        retire_event.retire.csr_wdata, item.csr_wdata);
            if (error_count != errors_before) begin
                $display("FAIL-CONTEXT commit=%0d kind=%s expected_pc=0x%08x observed_pc=0x%08x expected_instruction=0x%08x observed_instruction=0x%08x expected_csr=0x%03x observed_csr=0x%03x expected_trap=%0b observed_trap=%0b expected_cause=0x%08x observed_cause=0x%08x next_debug_surface=retire-trace",
                         index, item.instruction_kind,
                         item.pc, retire_event.retire.pc,
                         item.instruction, retire_event.retire.instruction,
                         item.csr_addr, retire_event.retire.csr_addr,
                         item.trap, retire_event.retire.trap,
                         item.trap_cause, retire_event.retire.trap_cause);
            end
        endfunction

        function void run_mismatch_probe();
            bit matched;
            matched = compare_field("probe", "instruction", 0,
                                    RV_CPU_TB_NOP ^ 32'h0000_1000,
                                    RV_CPU_TB_NOP, 1'b0);
            if (matched) begin
                error_count++;
                $display("FAIL category=probe intentional mismatch was not detected");
            end
        endfunction

        function void run_decoder_legality_checks();
            if (!reference_model.run_illegal_encoding_tests()) begin
                error_count++;
                $display("FAIL category=decoder-legality one or more focused checks failed");
            end
        endfunction

        function void timeout();
            error_count++;
            $display("FAIL category=timeout after %0d cycles with %0d retires",
                     RV_CPU_TB_TIMEOUT_CYCLES, checked_count);
        endfunction

        function void check_suppressed_retires(
            int unsigned reset_violations,
            int unsigned debug_hold_violations
        );
            if (reset_violations != 0 || debug_hold_violations != 0) begin
                error_count += reset_violations + debug_hold_violations;
                $display("FAIL category=trap-suppression reset_retires=%0d debug_hold_retires=%0d",
                         reset_violations, debug_hold_violations);
            end
        endfunction

        function void finalize(int unsigned load_use_stall_cycles);
            if (load_use_stall_cycles == 0) begin
                error_count++;
                $display("FAIL category=load_store load-use stall never fired");
            end
            if (checked_count < RV_CPU_TB_EXPECTED_RETIRES) begin
                error_count++;
                $display("FAIL category=summary expected %0d retires got %0d",
                         RV_CPU_TB_EXPECTED_RETIRES, checked_count);
            end
        endfunction
    endclass

    class rv_cpu_agent;
        rv_cpu_bfm bfm;
        rv_cpu_driver driver;
        rv_cpu_monitor monitor;

        function new(virtual rv_cpu_tb_if vif, mailbox observations, bit active_agent);
            bfm = new(vif);
            if (active_agent)
                driver = new(bfm);
            monitor = new(vif, observations);
        endfunction
    endclass

    class rv_cpu_env;
        virtual rv_cpu_tb_if vif;
        rv_cpu_tb_config tb_config;
        mailbox observations;
        mailbox committed_events;
        rv_cpu_agent agent;
        rv_cpu_reference_model_hook reference_model;
        rv_cpu_retirement_tracker tracker;
        rv_cpu_scoreboard scoreboard;

        function new(virtual rv_cpu_tb_if vif, rv_cpu_tb_config tb_config);
            this.vif = vif;
            this.tb_config = tb_config;
            observations = new();
            committed_events = new();
            reference_model = new();
            agent = new(vif, observations, tb_config.active_agent);
            tracker = new(observations, committed_events);
            scoreboard = new(committed_events, reference_model);
        endfunction

        task run();
            bit timed_out = 1'b0;
            if (!tb_config.active_agent || agent.driver == null) begin
                $display("RESULT: FAIL");
                $fatal(1, "rv_cpu_env smoke requires an active CPU agent");
            end
            scoreboard.run_decoder_legality_checks();
            reference_model.load_program(tb_config.program_path);
            scoreboard.run_mismatch_probe();
            fork
                agent.monitor.run();
                tracker.run();
                scoreboard.run();
                begin
                    agent.driver.run_smoke(tb_config.program_path);
                    wait (scoreboard.expected_complete);
                    repeat (10) @(posedge vif.clk);
                end
                begin
                    repeat (RV_CPU_TB_TIMEOUT_CYCLES) @(posedge vif.clk);
                    timed_out = 1'b1;
                    scoreboard.timeout();
                end
            join_any
            disable fork;

            scoreboard.check_suppressed_retires(
                agent.monitor.reset_retire_violations,
                agent.monitor.debug_hold_retire_violations
            );
            scoreboard.finalize(agent.monitor.load_use_stall_cycles);
            $display("TB summary: retires=%0d drain=%0d load_use_stall_cycles=%0d errors=%0d",
                     scoreboard.checked_count, scoreboard.drain_retires,
                     agent.monitor.load_use_stall_cycles, scoreboard.error_count);
            if (!timed_out && scoreboard.error_count == 0 &&
                reference_model.observed_commits >= RV_CPU_TB_EXPECTED_RETIRES) begin
                $display("RESULT: PASS");
                $finish;
            end
            $display("RESULT: FAIL");
            $fatal(1);
        endtask
    endclass
endpackage
