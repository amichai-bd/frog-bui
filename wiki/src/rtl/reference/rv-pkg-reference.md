# RV Package Reference Hint

Purpose: give the human-led `frog-bui` workshop a strong reference for the CPU package contract without placing RTL implementation under `src/` up front.

Use this as a design contract for issues #9 and #11. The implementation should still be created through the issue flow, reviewed, compiled, and adjusted when specs and tests reveal a better shape.

## Package Ownership

`rv_pkg.sv` should own shared CPU and platform constants, memory-map addresses, CSR IDs/reset values, packed structs, enums, and helper functions used across RTL, DV, and software-facing specs. Avoid duplicating opcode, ALU, memory, CSR, MMIO, VGA, UART-debug, or trace encodings in individual modules once the package exists.

## Quick Index

| Kind | Names |
| --- | --- |
| Parameters/localparams | RV_XLEN, RV_REG_COUNT, RV_REG_IDX_W, FROG_IMEM_SIZE_WORDS, FROG_DMEM_SIZE_WORDS, FROG_IMEM_SIZE_BYTES, FROG_DMEM_SIZE_BYTES, FROG_IMEM_BASE_ADDR, FROG_DMEM_BASE_ADDR, FROG_MMIO_BASE_ADDR, FROG_MMIO_SIZE_BYTES, FROG_VGA_BASE_ADDR, FROG_VGA_SIZE_BYTES, FROG_VGA_FONT_BASE_ADDR, FROG_VGA_FONT_SIZE_BYTES, FROG_VGA_TEXT_COLS, FROG_VGA_TEXT_ROWS, MMIO_HEX0_OFFSET, MMIO_HEX1_OFFSET, MMIO_HEX2_OFFSET, MMIO_HEX3_OFFSET, MMIO_HEX4_OFFSET, MMIO_HEX5_OFFSET, MMIO_LEDR_OFFSET, MMIO_SW_OFFSET, MMIO_KEY_OFFSET, MMIO_VGA_TEXT_COLOR_OFFSET, MMIO_VGA_STATUS_OFFSET, MMIO_PS2_DATA_OFFSET, MMIO_PS2_STATUS_OFFSET, MMIO_PS2_CONTROL_OFFSET, FROG_VGA_TEXT_COLOR_RESET, DEBUG_CTRL_OFFSET, DEBUG_STATUS_OFFSET, CSR_MTVEC, CSR_MSCRATCH, CSR_MEPC, CSR_MCAUSE, CSR_MTVAL, CSR_MISA, CSR_MCOUNTINHIBIT, CSR_CYCLE, CSR_TIME, CSR_INSTRET, CSR_CYCLEH, CSR_TIMEH, CSR_INSTRETH, CSR_MCYCLE, CSR_MINSTRET, CSR_MCYCLEH, CSR_MINSTRETH, CSR_FROG_LFSR, CSR_MVENDORID, CSR_MARCHID, CSR_MIMPID, CSR_MHARTID, CSR_MVENDORID_VALUE, CSR_MARCHID_VALUE, CSR_MIMPID_VALUE, CSR_MHARTID_VALUE, CSR_MISA_VALUE, CSR_MCOUNTINHIBIT_RESET, CSR_MCOUNTINHIBIT_WR_MASK, CSR_MCOUNTINHIBIT_CY_BIT, CSR_MCOUNTINHIBIT_IR_BIT, CSR_FROG_LFSR_RESET, CSR_FROG_LFSR_TAP_31, CSR_FROG_LFSR_TAP_21, CSR_FROG_LFSR_TAP_1, CSR_FROG_LFSR_TAP_0, CSR_MTVEC_RESET, CSR_MSCRATCH_RESET, CSR_MSCRATCH_WR_MASK, CSR_MCAUSE_ILLEGAL_INSTRUCTION, MMIO_REGS_RESET_VALUE, CSR_STATE_RESET_VALUE |
| Typedef structs/enums | t_fpga_inputs, t_fpga_outputs, t_vga_outputs, t_vga_color, t_vga_status, t_mmio_access, t_mmio_regs, t_mmio_ps2_pulses, t_mmio_ps2_status, t_opcode, t_imm_sel, t_alu_op, t_branch_cond_op, t_alu_sel, t_wb_sel, t_csr_op, t_ctrl, t_ctrl_Q102H, t_if_ctrl, t_decode_ctrl, t_wb2rf_req, t_retire, t_exe_ctrl, t_ma_ctrl, t_mem_opcode, t_core2mem_req, t_debug_mem_req, t_debug_mem_resp, t_wb_ctrl, t_csr_req, t_csr_state, t_csr_trap_req, t_csr_resp |
| Helper functions | mmio_access_from_req, mmio_merge_word, mmio_read_data_from_word |

## Reference Source

```systemverilog
// File: src/rtl/rv_cpu/rv_pkg.sv
// Project: FROG RV CPU
// Maintainer: FROG maintainers
// Header Added: 2026-05-05
// Description: RV CPU package constants and types.
// Responsibilities: Own shared CPU typedefs, memory-map constants, CSR constants, and interface structs.
// Spec: wiki/src/rtl/rv_cpu/HAS_rv_cpu.md; wiki/src/rtl/rv_cpu/MAS_rv_cpu.md

package rv_pkg;

    parameter int RV_XLEN = 32;
    parameter int RV_REG_COUNT = 32;
    parameter int RV_REG_IDX_W = 5;
    parameter int FROG_IMEM_SIZE_WORDS = 16 * 1024;
    parameter int FROG_DMEM_SIZE_WORDS = 16 * 1024;
    parameter int FROG_IMEM_SIZE_BYTES = FROG_IMEM_SIZE_WORDS * 4;
    parameter int FROG_DMEM_SIZE_BYTES = FROG_DMEM_SIZE_WORDS * 4;
    parameter logic [31:0] FROG_IMEM_BASE_ADDR = 32'h0000_0000;
    parameter logic [31:0] FROG_DMEM_BASE_ADDR = 32'h1000_0000;
    parameter logic [31:0] FROG_MMIO_BASE_ADDR = 32'h2000_0000;
    parameter int FROG_MMIO_SIZE_BYTES = 4 * 1024;
    parameter logic [31:0] FROG_VGA_BASE_ADDR = 32'h3000_0000;
    parameter int FROG_VGA_SIZE_BYTES = 4 * 1024;
    parameter logic [31:0] FROG_VGA_FONT_BASE_ADDR = 32'h3000_1000;
    parameter int FROG_VGA_FONT_SIZE_BYTES = 4 * 1024;
    parameter int FROG_VGA_TEXT_COLS = 80;
    parameter int FROG_VGA_TEXT_ROWS = 30;

    parameter logic [31:0] MMIO_HEX0_OFFSET = 32'h0000_0000;
    parameter logic [31:0] MMIO_HEX1_OFFSET = 32'h0000_0004;
    parameter logic [31:0] MMIO_HEX2_OFFSET = 32'h0000_0008;
    parameter logic [31:0] MMIO_HEX3_OFFSET = 32'h0000_000c;
    parameter logic [31:0] MMIO_HEX4_OFFSET = 32'h0000_0010;
    parameter logic [31:0] MMIO_HEX5_OFFSET = 32'h0000_0014;
    parameter logic [31:0] MMIO_LEDR_OFFSET = 32'h0000_0018;
    parameter logic [31:0] MMIO_SW_OFFSET = 32'h0000_001c;
    parameter logic [31:0] MMIO_KEY_OFFSET = 32'h0000_0020;
    parameter logic [31:0] MMIO_VGA_TEXT_COLOR_OFFSET = 32'h0000_0024;
    parameter logic [31:0] MMIO_VGA_STATUS_OFFSET = 32'h0000_0028;
    parameter logic [31:0] MMIO_PS2_DATA_OFFSET = 32'h0000_002c;
    parameter logic [31:0] MMIO_PS2_STATUS_OFFSET = 32'h0000_0030;
    parameter logic [31:0] MMIO_PS2_CONTROL_OFFSET = 32'h0000_0034;
    parameter logic [31:0] FROG_VGA_TEXT_COLOR_RESET = 32'h0000_00f4;
    parameter logic [31:0] DEBUG_CTRL_OFFSET = 32'h0000_0000;
    parameter logic [31:0] DEBUG_STATUS_OFFSET = 32'h0000_0004;
    parameter logic [11:0] CSR_MTVEC = 12'h305;
    parameter logic [11:0] CSR_MSCRATCH = 12'h340;
    parameter logic [11:0] CSR_MEPC = 12'h341;
    parameter logic [11:0] CSR_MCAUSE = 12'h342;
    parameter logic [11:0] CSR_MTVAL = 12'h343;
    parameter logic [11:0] CSR_MISA = 12'h301;
    parameter logic [11:0] CSR_MCOUNTINHIBIT = 12'h320;
    parameter logic [11:0] CSR_CYCLE = 12'hc00;
    parameter logic [11:0] CSR_TIME = 12'hc01;
    parameter logic [11:0] CSR_INSTRET = 12'hc02;
    parameter logic [11:0] CSR_CYCLEH = 12'hc80;
    parameter logic [11:0] CSR_TIMEH = 12'hc81;
    parameter logic [11:0] CSR_INSTRETH = 12'hc82;
    parameter logic [11:0] CSR_MCYCLE = 12'hb00;
    parameter logic [11:0] CSR_MINSTRET = 12'hb02;
    parameter logic [11:0] CSR_MCYCLEH = 12'hb80;
    parameter logic [11:0] CSR_MINSTRETH = 12'hb82;
    parameter logic [11:0] CSR_FROG_LFSR = 12'h7c0;
    parameter logic [11:0] CSR_MVENDORID = 12'hf11;
    parameter logic [11:0] CSR_MARCHID = 12'hf12;
    parameter logic [11:0] CSR_MIMPID = 12'hf13;
    parameter logic [11:0] CSR_MHARTID = 12'hf14;
    parameter logic [31:0] CSR_MVENDORID_VALUE = 32'h0000_0000;
    parameter logic [31:0] CSR_MARCHID_VALUE = 32'h0000_0001;
    parameter logic [31:0] CSR_MIMPID_VALUE = 32'h0000_0001;
    parameter logic [31:0] CSR_MHARTID_VALUE = 32'h0000_0000;
    parameter logic [31:0] CSR_MISA_VALUE = 32'h4000_0100;
    parameter logic [31:0] CSR_MCOUNTINHIBIT_RESET = 32'h0000_0000;
    parameter logic [31:0] CSR_MCOUNTINHIBIT_WR_MASK = 32'h0000_0005;
    parameter int CSR_MCOUNTINHIBIT_CY_BIT = 0;
    parameter int CSR_MCOUNTINHIBIT_IR_BIT = 2;
    parameter logic [31:0] CSR_FROG_LFSR_RESET = 32'h0000_0001;
    parameter int CSR_FROG_LFSR_TAP_31 = 31;
    parameter int CSR_FROG_LFSR_TAP_21 = 21;
    parameter int CSR_FROG_LFSR_TAP_1 = 1;
    parameter int CSR_FROG_LFSR_TAP_0 = 0;
    parameter logic [31:0] CSR_MTVEC_RESET = 32'h0000_0000;
    parameter logic [31:0] CSR_MSCRATCH_RESET = 32'h0000_0000;
    parameter logic [31:0] CSR_MSCRATCH_WR_MASK = 32'hffff_ffff;
    parameter logic [31:0] CSR_MCAUSE_ILLEGAL_INSTRUCTION = 32'h0000_0002;

    typedef struct packed {
        logic [9:0] sw;
        logic [1:0] key;
        logic       ps2_clk;
        logic       ps2_data;
    } t_fpga_inputs;

    typedef struct packed {
        logic [7:0] hex0;
        logic [7:0] hex1;
        logic [7:0] hex2;
        logic [7:0] hex3;
        logic [7:0] hex4;
        logic [7:0] hex5;
        logic [9:0] ledr;
    } t_fpga_outputs;

    typedef struct packed {
        logic [3:0] b;
        logic [3:0] g;
        logic       hs;
        logic [3:0] r;
        logic       vs;
    } t_vga_outputs;

    typedef struct packed {
        logic [3:0] r;
        logic [3:0] g;
        logic [3:0] b;
    } t_vga_color;

    typedef struct packed {
        logic visible;
        logic hblank;
        logic vblank;
    } t_vga_status;

    typedef struct packed {
        logic [31:0] local_addr;
        logic [31:0] word_offset;
        logic [3:0]  byte_en;
        logic [31:0] wr_data;
    } t_mmio_access;

    typedef struct packed {
        logic [5:0][31:0] hex;
        logic [31:0]      ledr;
        logic [31:0]      vga_text_color;
        logic             ps2_enable;
    } t_mmio_regs;

    typedef struct packed {
        logic clear_fifo;
        logic clear_errors;
    } t_mmio_ps2_pulses;

    typedef struct packed {
        logic [9:0] rd_entry;
        logic       rd_valid;
        logic       fifo_empty;
        logic       fifo_full;
        logic [3:0] fifo_count;
        logic       overflow_seen;
        logic       parity_error_seen;
        logic       frame_error_seen;
        logic       error_seen;
    } t_mmio_ps2_status;

    localparam t_mmio_regs MMIO_REGS_RESET_VALUE = '{
        vga_text_color: FROG_VGA_TEXT_COLOR_RESET,
        default:        '0
    };

    function automatic t_mmio_access mmio_access_from_req(
        input logic [31:0] address,
        input logic [31:0] wr_data,
        input logic [3:0]  byte_en,
        input logic [31:0] base_addr
    );
        t_mmio_access access;

        access.local_addr  = address - base_addr;
        access.word_offset = {access.local_addr[31:2], 2'b00};
        access.byte_en     = byte_en << access.local_addr[1:0];

        unique case (byte_en)
            4'b0001,
            4'b0011: access.wr_data = wr_data << (access.local_addr[1:0] * 8);
            default: access.wr_data = wr_data;
        endcase

        return access;
    endfunction

    function automatic logic [31:0] mmio_merge_word(
        input logic [31:0] current_word,
        input logic [31:0] wr_data,
        input logic [3:0]  byte_en
    );
        logic [31:0] merged_word;

        merged_word = current_word;
        if (byte_en[0]) merged_word[7:0]   = wr_data[7:0];
        if (byte_en[1]) merged_word[15:8]  = wr_data[15:8];
        if (byte_en[2]) merged_word[23:16] = wr_data[23:16];
        if (byte_en[3]) merged_word[31:24] = wr_data[31:24];

        return merged_word;
    endfunction

    function automatic logic [31:0] mmio_read_data_from_word(
        input logic [31:0] word,
        input t_mmio_access access,
        input logic [3:0] req_byte_en,
        input logic is_signed
    );
        logic [31:0] aligned_word;
        logic [31:0] shifted_data;

        aligned_word = mmio_merge_word(32'b0, word, access.byte_en);
        shifted_data = aligned_word >> (access.local_addr[1:0] * 8);

        unique case (req_byte_en)
            4'b0001: return is_signed ? {{24{shifted_data[7]}}, shifted_data[7:0]}
                                      : {24'b0, shifted_data[7:0]};
            4'b0011: return is_signed ? {{16{shifted_data[15]}}, shifted_data[15:0]}
                                      : {16'b0, shifted_data[15:0]};
            default: return shifted_data;
        endcase
    endfunction

    typedef enum logic [6:0] {
        LOAD     = 7'b0000011,
        MISC_MEM = 7'b0001111,
        I_OP     = 7'b0010011,
        AUIPC    = 7'b0010111,
        STORE    = 7'b0100011,
        R_OP     = 7'b0110011,
        LUI      = 7'b0110111,
        BRANCH   = 7'b1100011,
        JALR     = 7'b1100111,
        JAL      = 7'b1101111,
        SYSTEM   = 7'b1110011
    } t_opcode;

    typedef enum logic [2:0] {
        IMM_I_TYPE,
        IMM_S_TYPE,
        IMM_B_TYPE,
        IMM_U_TYPE,
        IMM_J_TYPE,
        IMM_ZERO
    } t_imm_sel;

    typedef enum logic [3:0] {
        ALU_ADD,
        ALU_SUB,
        ALU_SLL,
        ALU_SLT,
        ALU_SLTU,
        ALU_XOR,
        ALU_SRL,
        ALU_SRA,
        ALU_OR,
        ALU_AND,
        ALU_PASS_A,
        ALU_PASS_B
    } t_alu_op;

    typedef enum logic [2:0] {
        BRANCH_COND_NONE,
        BRANCH_COND_BEQ,
        BRANCH_COND_BNE,
        BRANCH_COND_BLT,
        BRANCH_COND_BGE,
        BRANCH_COND_BLTU,
        BRANCH_COND_BGEU,
        BRANCH_COND_ALWAYS
    } t_branch_cond_op;

    typedef enum logic [2:0] {
        SEL_REG_DATA1,
        SEL_REG_DATA2,
        SEL_IMM,
        SEL_PC,
        SEL_ZERO
    } t_alu_sel;

    typedef enum logic [1:0] {
        SEL_ALU_OUT,
        SEL_DMEM_RD_DATA,
        SEL_PC_PLUS4,
        SEL_CSR_RD_DATA
    } t_wb_sel;

    typedef enum logic [1:0] {
        CSR_OP_NONE,
        CSR_OP_WRITE,
        CSR_OP_SET,
        CSR_OP_CLEAR
    } t_csr_op;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] rd;
        logic [RV_REG_IDX_W-1:0] rs1;
        logic [RV_REG_IDX_W-1:0] rs2;
        logic                 uses_rs1;
        logic                 uses_rs2;
        t_imm_sel             imm_sel;
        t_alu_sel             sel_alu_in1;
        t_alu_sel             sel_alu_in2;
        t_alu_op              alu_op;
        t_branch_cond_op      branch_cond_op;
        t_wb_sel              mem_wb_sel;
        t_wb_sel              wb_sel;
        logic [3:0]           dmem_byte_en;
        logic                 dmem_wr_en;
        logic                 dmem_rd_en;
        logic                 dmem_sign_ext;
        logic                 reg_write_en;
        logic                 is_load;
        logic                 is_branch;
        logic                 is_jump;
        logic                 is_jalr;
        logic                 csr_en;
        t_csr_op              csr_op;
        logic [11:0]          csr_addr;
        logic                 csr_imm_en;
        logic [4:0]           csr_imm;
        logic                 illegal_instruction;
        logic                 is_mret;
    } t_ctrl;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] rd;
        logic [RV_REG_IDX_W-1:0] rs1;
        logic [RV_REG_IDX_W-1:0] rs2;
        t_alu_sel                sel_alu_in1;
        t_alu_sel                sel_alu_in2;
        t_alu_op                 alu_op;
        t_branch_cond_op         branch_cond_op;
        t_wb_sel                 mem_wb_sel;
        t_wb_sel                 wb_sel;
        logic [3:0]              dmem_byte_en;
        logic                    dmem_wr_en;
        logic                    dmem_rd_en;
        logic                    dmem_sign_ext;
        logic                    reg_write_en;
        logic                    is_load;
        logic                    is_branch;
        logic                    is_jump;
        logic                    is_jalr;
        logic                    csr_en;
        t_csr_op                 csr_op;
        logic [11:0]             csr_addr;
        logic                    csr_imm_en;
        logic [4:0]              csr_imm;
        logic                    illegal_instruction;
        logic                    is_mret;
    } t_ctrl_Q102H;

    typedef struct packed {
        logic ready_Q100H;
        logic ready_Q101H;
        logic sel_next_pc_alu_out_Q102H;
    } t_if_ctrl;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] reg_src1_Q101H;
        logic [RV_REG_IDX_W-1:0] reg_src2_Q101H;
        t_imm_sel sel_imm_type_Q101H;
    } t_decode_ctrl;

    typedef struct packed {
        logic                    reg_write_en_Q104H;
        logic [RV_REG_IDX_W-1:0] reg_dst_Q104H;
        logic [RV_XLEN-1:0]      data_Q104H;
    } t_wb2rf_req;

    typedef struct packed {
        logic [RV_XLEN-1:0]      pc;
        logic [RV_XLEN-1:0]      instruction;
        logic                    rf_write_en;
        logic [RV_REG_IDX_W-1:0] rf_rd;
        logic [RV_XLEN-1:0]      rf_data;
    } t_retire;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] rs1_Q102H;
        logic [RV_REG_IDX_W-1:0] rs2_Q102H;
        logic [RV_REG_IDX_W-1:0] rd_Q103H;
        logic [RV_REG_IDX_W-1:0] rd_Q104H;
        logic reg_write_en_Q103H;
        logic reg_write_en_Q104H;
        t_alu_sel sel_alu_in1_Q102H;
        t_alu_sel sel_alu_in2_Q102H;
        t_alu_op alu_op;
        t_branch_cond_op branch_cond_op;
        logic is_jalr_Q102H;
        logic csr_en_Q102H;
        t_csr_op csr_op_Q102H;
        logic [11:0] csr_addr_Q102H;
        logic csr_imm_en_Q102H;
        logic [4:0] csr_imm_Q102H;
        logic illegal_instruction_Q102H;
        logic is_mret_Q102H;
    } t_exe_ctrl;

    typedef struct packed {
        logic ready_Q103H;
        t_wb_sel sel_wb_Q103H;
        logic dmem_wr_en_Q103H;
        logic dmem_rd_en_Q103H;
        logic [3:0] dmem_byte_en_Q103H;
        logic dmem_sign_ext_Q103H;
    } t_ma_ctrl;

    typedef enum logic {
        MEM_OPCODE_READ,
        MEM_OPCODE_WRITE
    } t_mem_opcode;

    typedef struct packed {
        t_mem_opcode     opcode;
        logic [31:0]     address;
        logic [31:0]     wr_data;
        logic [3:0]      byte_en;
        logic            is_signed;
    } t_core2mem_req;

    typedef struct packed {
        t_mem_opcode opcode;
        logic [31:0] address;
        logic [31:0] wr_data;
        logic [3:0]  byte_en;
    } t_debug_mem_req;

    typedef struct packed {
        logic [7:0]  status;
        logic [31:0] rd_data;
    } t_debug_mem_resp;

    typedef struct packed {
        t_wb_sel sel_wb_Q104H;
        logic reg_write_en_Q104H;
        logic [RV_REG_IDX_W-1:0] reg_dst_Q104H;
    } t_wb_ctrl;

    typedef struct packed {
        t_csr_op     op;
        logic [11:0] addr;
        logic [31:0] wr_data;
    } t_csr_req;

    typedef struct packed {
        logic [31:0] mcycle;
        logic [31:0] mcycleh;
        logic [31:0] minstret;
        logic [31:0] minstreth;
        logic [31:0] mcountinhibit;
        logic [31:0] frog_lfsr;
        logic [31:0] mtvec;
        logic [31:0] mscratch;
        logic [31:0] mepc;
        logic [31:0] mcause;
        logic [31:0] mtval;
    } t_csr_state;

    localparam t_csr_state CSR_STATE_RESET_VALUE = '{
        mcountinhibit: CSR_MCOUNTINHIBIT_RESET,
        frog_lfsr:     CSR_FROG_LFSR_RESET,
        mtvec:         CSR_MTVEC_RESET,
        mscratch:      CSR_MSCRATCH_RESET,
        default:       '0
    };

    typedef struct packed {
        logic        illegal_instruction;
        logic        mret;
        logic [31:0] pc;
        logic [31:0] instruction;
    } t_csr_trap_req;

    typedef struct packed {
        logic [31:0] rd_data;
        logic        illegal;
        logic        redirect;
        logic [31:0] redirect_pc;
    } t_csr_resp;

endpackage
```
