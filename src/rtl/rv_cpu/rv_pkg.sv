// FROG RV CPU shared package.
// Owns early architectural constants, memory-map constants, enums, structs,
// and helper functions used by RTL, DV, SW-facing specs, and later FPGA flows.

package rv_pkg;

    parameter int RV_XLEN = 32;
    parameter int RV_INSN_W = 32;
    parameter int RV_ADDR_W = 32;
    parameter int RV_REG_COUNT = 32;
    parameter int RV_REG_IDX_W = $clog2(RV_REG_COUNT);

    // Register x0 is hardwired to zero by the register-file baseline.
    parameter logic [RV_REG_IDX_W-1:0] RV_REG_ZERO = '0;
    parameter logic [RV_ADDR_W-1:0] RV_RESET_PC = 32'h0000_0000;

    // BEGIN GENERATED FROG MEMORY MAP
    // Generated from cfg/memory_map.yaml (20e20775ff805992970ecbd0f9b3929b365418439046ce60162a354247ea8a19); do not edit.
    parameter int FROG_IMEM_SIZE_BYTES = 32'h0001_0000; // cfg: regions.imem.size
    parameter int FROG_DMEM_SIZE_BYTES = 32'h0001_0000; // cfg: regions.dmem.size
    parameter int FROG_IMEM_SIZE_WORDS = FROG_IMEM_SIZE_BYTES / 4;
    parameter int FROG_DMEM_SIZE_WORDS = FROG_DMEM_SIZE_BYTES / 4;
    parameter int FROG_IMEM_WORD_IDX_W = $clog2(FROG_IMEM_SIZE_WORDS);
    parameter int FROG_DMEM_WORD_IDX_W = $clog2(FROG_DMEM_SIZE_WORDS);
    parameter logic [RV_ADDR_W-1:0] FROG_IMEM_BASE_ADDR = 32'h0000_0000; // cfg: regions.imem.base
    parameter logic [RV_ADDR_W-1:0] FROG_DMEM_BASE_ADDR = 32'h1000_0000; // cfg: regions.dmem.base
    parameter logic [RV_ADDR_W-1:0] FROG_MMIO_BASE_ADDR = 32'h2000_0000; // cfg: regions.mmio.base
    parameter int FROG_MMIO_SIZE_BYTES = 32'h0001_0000; // cfg: regions.mmio.size
    parameter logic [RV_ADDR_W-1:0] FROG_UART_DEBUG_BASE_ADDR = 32'h2000_0000; // cfg: regions.uart_debug.base
    parameter int FROG_UART_DEBUG_SIZE_BYTES = 32'h0000_0100; // cfg: regions.uart_debug.size
    parameter logic [RV_ADDR_W-1:0] FROG_VGA_TEXT_BASE_ADDR = 32'h2000_1000; // cfg: regions.vga_text.base
    parameter int FROG_VGA_TEXT_SIZE_BYTES = 32'h0000_1000; // cfg: regions.vga_text.size
    parameter logic [RV_ADDR_W-1:0] FROG_VGA_FONT_BASE_ADDR = 32'h2000_2000; // cfg: regions.vga_font.base
    parameter int FROG_VGA_FONT_SIZE_BYTES = 32'h0000_1000; // cfg: regions.vga_font.size
    parameter int FROG_VGA_TEXT_SIZE_WORDS = FROG_VGA_TEXT_SIZE_BYTES / 4;
    parameter int FROG_VGA_FONT_SIZE_WORDS = FROG_VGA_FONT_SIZE_BYTES / 4;
    parameter int FROG_VGA_BYTE_IDX_W = $clog2(FROG_VGA_TEXT_SIZE_BYTES);
    parameter int FROG_VGA_WORD_IDX_W = $clog2(FROG_VGA_TEXT_SIZE_WORDS);
    parameter int FROG_VGA_TEXT_COLS = 80; // cfg: registers.vga.text_columns
    parameter int FROG_VGA_TEXT_ROWS = 30; // cfg: registers.vga.text_rows
    parameter int FROG_VGA_GLYPH_WIDTH = 8; // cfg: registers.vga.glyph_width
    parameter int FROG_VGA_GLYPH_HEIGHT = 16; // cfg: registers.vga.glyph_height
    parameter int FROG_VGA_FONT_GLYPHS = 256; // cfg: registers.vga.glyph_count
    parameter int FROG_VGA_TEXT_VISIBLE_BYTES = FROG_VGA_TEXT_COLS * FROG_VGA_TEXT_ROWS;
    parameter int FROG_VGA_H_VISIBLE = 640; // cfg: registers.vga.timing.h_visible
    parameter int FROG_VGA_H_FRONT_PORCH = 16; // cfg: registers.vga.timing.h_front_porch
    parameter int FROG_VGA_H_SYNC = 96; // cfg: registers.vga.timing.h_sync
    parameter int FROG_VGA_H_BACK_PORCH = 48; // cfg: registers.vga.timing.h_back_porch
    parameter int FROG_VGA_H_TOTAL = FROG_VGA_H_VISIBLE + FROG_VGA_H_FRONT_PORCH +
                                     FROG_VGA_H_SYNC + FROG_VGA_H_BACK_PORCH;
    parameter int FROG_VGA_V_VISIBLE = 480; // cfg: registers.vga.timing.v_visible
    parameter int FROG_VGA_V_FRONT_PORCH = 10; // cfg: registers.vga.timing.v_front_porch
    parameter int FROG_VGA_V_SYNC = 2; // cfg: registers.vga.timing.v_sync
    parameter int FROG_VGA_V_BACK_PORCH = 33; // cfg: registers.vga.timing.v_back_porch
    parameter int FROG_VGA_V_TOTAL = FROG_VGA_V_VISIBLE + FROG_VGA_V_FRONT_PORCH +
                                     FROG_VGA_V_SYNC + FROG_VGA_V_BACK_PORCH;

    // Word-aligned device offsets within the MMIO aperture.
    parameter logic [31:0] MMIO_STATUS_OFFSET = 32'h0000_0000; // cfg: registers.uart_debug.offsets.status
    parameter logic [31:0] MMIO_CONTROL_OFFSET = 32'h0000_0004; // cfg: registers.uart_debug.offsets.control
    parameter logic [31:0] MMIO_RX_DATA_OFFSET = 32'h0000_0008; // cfg: registers.uart_debug.offsets.rx_data
    parameter logic [31:0] MMIO_TX_DATA_OFFSET = 32'h0000_000c; // cfg: registers.uart_debug.offsets.tx_data
    parameter logic [31:0] MMIO_DEBUG_ADDR_OFFSET = 32'h0000_0010; // cfg: registers.uart_debug.offsets.debug_addr
    parameter logic [31:0] MMIO_DEBUG_DATA_OFFSET = 32'h0000_0014; // cfg: registers.uart_debug.offsets.debug_data
    parameter logic [31:0] MMIO_HEX0_OFFSET = 32'h0000_0020; // cfg: registers.board.offsets.hex0
    parameter logic [31:0] MMIO_HEX1_OFFSET = 32'h0000_0024; // cfg: registers.board.offsets.hex1
    parameter logic [31:0] MMIO_HEX2_OFFSET = 32'h0000_0028; // cfg: registers.board.offsets.hex2
    parameter logic [31:0] MMIO_HEX3_OFFSET = 32'h0000_002c; // cfg: registers.board.offsets.hex3
    parameter logic [31:0] MMIO_HEX4_OFFSET = 32'h0000_0030; // cfg: registers.board.offsets.hex4
    parameter logic [31:0] MMIO_HEX5_OFFSET = 32'h0000_0034; // cfg: registers.board.offsets.hex5
    parameter logic [31:0] MMIO_LEDR_OFFSET = 32'h0000_0038; // cfg: registers.board.offsets.ledr
    parameter logic [31:0] MMIO_SW_OFFSET = 32'h0000_003c; // cfg: registers.board.offsets.switches
    parameter logic [31:0] MMIO_KEY_OFFSET = 32'h0000_0040; // cfg: registers.board.offsets.keys
    parameter logic [31:0] MMIO_VGA_TEXT_COLOR_OFFSET = 32'h0000_0044; // cfg: registers.board.offsets.vga_text_color
    parameter logic [31:0] MMIO_VGA_STATUS_OFFSET = 32'h0000_0048; // cfg: registers.board.offsets.vga_status
    parameter logic [31:0] MMIO_PS2_DATA_OFFSET = 32'h0000_004c; // cfg: registers.board.offsets.ps2_data
    parameter logic [31:0] MMIO_PS2_STATUS_OFFSET = 32'h0000_0050; // cfg: registers.board.offsets.ps2_status
    parameter logic [31:0] MMIO_PS2_CONTROL_OFFSET = 32'h0000_0054; // cfg: registers.board.offsets.ps2_control
    // Writable/readable masks force reserved register bits to zero.
    parameter int          UART_TERMINAL_FIFO_DEPTH = 16; // cfg: registers.uart_debug.terminal.fifo_depth
    parameter int          UART_TERMINAL_COUNT_W = $clog2(UART_TERMINAL_FIFO_DEPTH + 1);
    parameter logic [31:0] MMIO_UART_STATUS_RD_MASK = 32'h0000_1fff; // cfg: registers.uart_debug.read_masks.status
    parameter int          MMIO_UART_STATUS_RX_READY_BIT = 0; // cfg: registers.uart_debug.terminal.status_fields.rx_ready
    parameter int          MMIO_UART_STATUS_TX_READY_BIT = 1; // cfg: registers.uart_debug.terminal.status_fields.tx_ready
    parameter int          MMIO_UART_STATUS_RX_FULL_BIT = 2; // cfg: registers.uart_debug.terminal.status_fields.rx_full
    parameter int          MMIO_UART_STATUS_TX_BUSY_BIT = 3; // cfg: registers.uart_debug.terminal.status_fields.tx_busy
    parameter int          MMIO_UART_STATUS_RX_COUNT_LSB = 4; // cfg: registers.uart_debug.terminal.status_fields.rx_count
    parameter int          MMIO_UART_STATUS_RX_OVERFLOW_BIT = 9; // cfg: registers.uart_debug.terminal.status_fields.rx_overflow_seen
    parameter int          MMIO_UART_STATUS_RX_FRAME_ERROR_BIT = 10; // cfg: registers.uart_debug.terminal.status_fields.rx_frame_error_seen
    parameter int          MMIO_UART_STATUS_TX_OVERFLOW_BIT = 11; // cfg: registers.uart_debug.terminal.status_fields.tx_overflow_seen
    parameter int          MMIO_UART_STATUS_ACTIVE_BIT = 12; // cfg: registers.uart_debug.terminal.status_fields.active
    parameter logic [31:0] MMIO_UART_RX_DATA_RD_MASK = 32'h0000_00ff; // cfg: registers.uart_debug.read_masks.rx_data
    parameter logic [31:0] MMIO_UART_TX_DATA_WR_MASK = 32'h0000_00ff; // cfg: registers.uart_debug.write_masks.tx_data
    parameter logic [31:0] MMIO_UART_CONTROL_WR_MASK = 32'h0000_0003; // cfg: registers.uart_debug.write_masks.control
    parameter int          MMIO_UART_CONTROL_CLEAR_RX_BIT = 0; // cfg: registers.uart_debug.terminal.control_fields.clear_rx
    parameter int          MMIO_UART_CONTROL_CLEAR_ERRORS_BIT = 1; // cfg: registers.uart_debug.terminal.control_fields.clear_errors
    parameter logic [31:0] MMIO_HEX_WR_MASK = 32'h0000_00ff; // cfg: registers.board.write_masks.hex0_hex5
    parameter logic [31:0] MMIO_LEDR_WR_MASK = 32'h0000_03ff; // cfg: registers.board.write_masks.ledr
    parameter logic [31:0] MMIO_VGA_TEXT_COLOR_WR_MASK = 32'h0000_00ff; // cfg: registers.board.write_masks.vga_text_color
    parameter logic [31:0] MMIO_VGA_STATUS_RD_MASK = 32'h0000_0007; // cfg: registers.board.read_masks.vga_status
    parameter int MMIO_VGA_STATUS_VISIBLE_BIT = 0; // cfg: registers.vga.status_bits.visible
    parameter int MMIO_VGA_STATUS_HBLANK_BIT = 1; // cfg: registers.vga.status_bits.hblank
    parameter int MMIO_VGA_STATUS_VBLANK_BIT = 2; // cfg: registers.vga.status_bits.vblank
    parameter int          PS2_FIFO_DEPTH = 8; // cfg: registers.board.ps2.fifo_depth
    parameter logic [31:0] MMIO_PS2_DATA_RD_MASK = 32'h0000_03ff; // cfg: registers.board.read_masks.ps2_data
    parameter int          MMIO_PS2_DATA_PARITY_ERROR_BIT = 8; // cfg: registers.board.ps2.data_fields.parity_error
    parameter int          MMIO_PS2_DATA_FRAME_ERROR_BIT = 9; // cfg: registers.board.ps2.data_fields.frame_error
    parameter logic [31:0] MMIO_PS2_STATUS_RD_MASK = 32'h0000_07ff; // cfg: registers.board.read_masks.ps2_status
    parameter int          MMIO_PS2_STATUS_VALID_BIT = 0; // cfg: registers.board.ps2.status_fields.valid
    parameter int          MMIO_PS2_STATUS_EMPTY_BIT = 1; // cfg: registers.board.ps2.status_fields.empty
    parameter int          MMIO_PS2_STATUS_FULL_BIT = 2; // cfg: registers.board.ps2.status_fields.full
    parameter int          MMIO_PS2_STATUS_COUNT_LSB = 3; // cfg: registers.board.ps2.status_fields.fifo_count
    parameter int          MMIO_PS2_STATUS_OVERFLOW_BIT = 7; // cfg: registers.board.ps2.status_fields.overflow_seen
    parameter int          MMIO_PS2_STATUS_PARITY_ERROR_BIT = 8; // cfg: registers.board.ps2.status_fields.parity_error_seen
    parameter int          MMIO_PS2_STATUS_FRAME_ERROR_BIT = 9; // cfg: registers.board.ps2.status_fields.frame_error_seen
    parameter int          MMIO_PS2_STATUS_ERROR_BIT = 10; // cfg: registers.board.ps2.status_fields.error_seen
    parameter logic [31:0] MMIO_PS2_CONTROL_RD_MASK = 32'h0000_0001; // cfg: registers.board.read_masks.ps2_control
    parameter logic [31:0] MMIO_PS2_CONTROL_WR_MASK = 32'h0000_0007; // cfg: registers.board.write_masks.ps2_control
    parameter int          MMIO_PS2_CONTROL_ENABLE_BIT = 0; // cfg: registers.board.ps2.control_fields.enable
    parameter int          MMIO_PS2_CONTROL_CLEAR_FIFO_BIT = 1; // cfg: registers.board.ps2.control_fields.clear_fifo
    parameter int          MMIO_PS2_CONTROL_CLEAR_ERRORS_BIT = 2; // cfg: registers.board.ps2.control_fields.clear_errors
    parameter logic [31:0] FROG_VGA_TEXT_COLOR_RESET = 32'h0000_00f4; // cfg: registers.board.reset_values.vga_text_color
    // END GENERATED FROG MEMORY MAP

    parameter logic [11:0] CSR_MISA = 12'h301;
    parameter logic [11:0] CSR_MTVEC = 12'h305;
    parameter logic [11:0] CSR_MCOUNTINHIBIT = 12'h320;
    parameter logic [11:0] CSR_MSCRATCH = 12'h340;
    parameter logic [11:0] CSR_MEPC = 12'h341;
    parameter logic [11:0] CSR_MCAUSE = 12'h342;
    parameter logic [11:0] CSR_MTVAL = 12'h343;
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
    parameter logic [31:0] CSR_MCAUSE_INSTRUCTION_ADDR_MISALIGNED = 32'h0000_0000;
    parameter logic [31:0] CSR_MCAUSE_ILLEGAL_INSTRUCTION          = 32'h0000_0002;
    parameter logic [31:0] CSR_MCAUSE_LOAD_ADDR_MISALIGNED        = 32'h0000_0004;
    parameter logic [31:0] CSR_MCAUSE_STORE_ADDR_MISALIGNED       = 32'h0000_0006;
    parameter logic [2:0]  RV_FUNCT3_FENCE   = 3'b000;
    parameter logic [2:0]  RV_FUNCT3_FENCE_I = 3'b001;
    parameter logic [31:0] RV_INSN_FENCE_I   = 32'h0000_100f;

    // SYSTEM/CSR instruction encodings used by the bounded machine-mode path.
    parameter logic [2:0] RV_FUNCT3_SYSTEM_PRIV = 3'b000;
    parameter logic [2:0] RV_FUNCT3_CSRRW       = 3'b001;
    parameter logic [2:0] RV_FUNCT3_CSRRS       = 3'b010;
    parameter logic [2:0] RV_FUNCT3_CSRRC       = 3'b011;
    parameter logic [2:0] RV_FUNCT3_CSRRWI      = 3'b101;
    parameter logic [2:0] RV_FUNCT3_CSRRSI      = 3'b110;
    parameter logic [2:0] RV_FUNCT3_CSRRCI      = 3'b111;
    parameter logic [31:0] RV_INSN_MRET          = 32'h3020_0073;

    // Baseline decode funct fields shared by the control decoder.
    parameter logic [2:0] RV_FUNCT3_ADD_SUB = 3'b000;
    parameter logic [2:0] RV_FUNCT3_SLL     = 3'b001;
    parameter logic [2:0] RV_FUNCT3_SLT     = 3'b010;
    parameter logic [2:0] RV_FUNCT3_SLTU    = 3'b011;
    parameter logic [2:0] RV_FUNCT3_XOR     = 3'b100;
    parameter logic [2:0] RV_FUNCT3_SRL_SRA = 3'b101;
    parameter logic [2:0] RV_FUNCT3_OR      = 3'b110;
    parameter logic [2:0] RV_FUNCT3_AND     = 3'b111;
    parameter logic       RV_FUNCT7_ALT_BIT = 1'b1;

    // Load/store width funct3 fields; only loads use the unsigned variants.
    parameter logic [2:0] RV_FUNCT3_MEM_BYTE   = 3'b000;
    parameter logic [2:0] RV_FUNCT3_MEM_HALF   = 3'b001;
    parameter logic [2:0] RV_FUNCT3_MEM_WORD   = 3'b010;
    parameter logic [2:0] RV_FUNCT3_MEM_BYTE_U = 3'b100;
    parameter logic [2:0] RV_FUNCT3_MEM_HALF_U = 3'b101;

    // Branch funct3 fields (not the same mapping as ALU funct3).
    typedef enum logic [2:0] {
        RV_FUNCT3_BEQ  = 3'b000,
        RV_FUNCT3_BNE  = 3'b001,
        RV_FUNCT3_BLT  = 3'b100,
        RV_FUNCT3_BGE  = 3'b101,
        RV_FUNCT3_BLTU = 3'b110,
        RV_FUNCT3_BGEU = 3'b111
    } t_branch_funct3;

    // Request byte enables are width-relative. The memory side shifts them by
    // the access offset, so control never needs the address to build them.
    parameter logic [3:0] MEM_BYTE_EN_NONE = 4'b0000;
    parameter logic [3:0] MEM_BYTE_EN_BYTE = 4'b0001;
    parameter logic [3:0] MEM_BYTE_EN_HALF = 4'b0011;
    parameter logic [3:0] MEM_BYTE_EN_WORD = 4'b1111;

    typedef enum logic [6:0] {
        OPCODE_LOAD     = 7'b0000011,
        OPCODE_MISC_MEM = 7'b0001111,
        OPCODE_I_OP     = 7'b0010011,
        OPCODE_AUIPC    = 7'b0010111,
        OPCODE_STORE    = 7'b0100011,
        OPCODE_R_OP     = 7'b0110011,
        OPCODE_LUI      = 7'b0110111,
        OPCODE_BRANCH   = 7'b1100011,
        OPCODE_JALR     = 7'b1100111,
        OPCODE_JAL      = 7'b1101111,
        OPCODE_SYSTEM   = 7'b1110011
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
        ALU_SEL_RS1,
        ALU_SEL_RS2,
        ALU_SEL_IMM,
        ALU_SEL_PC,
        ALU_SEL_ZERO
    } t_alu_sel;

    typedef enum logic [2:0] {
        BRANCH_NONE,
        BRANCH_BEQ,
        BRANCH_BNE,
        BRANCH_BLT,
        BRANCH_BGE,
        BRANCH_BLTU,
        BRANCH_BGEU,
        BRANCH_ALWAYS
    } t_branch_kind;

    typedef enum logic [2:0] {
        MEM_ACCESS_NONE,
        MEM_ACCESS_BYTE,
        MEM_ACCESS_HALF,
        MEM_ACCESS_WORD,
        MEM_ACCESS_BYTE_U,
        MEM_ACCESS_HALF_U
    } t_mem_access_width;

    typedef enum logic [1:0] {
        MEM_CMD_NONE,
        MEM_CMD_READ,
        MEM_CMD_WRITE
    } t_mem_cmd;

    typedef t_mem_cmd t_mem_opcode;

    // Address windows the load/store path decodes.
    typedef enum logic [2:0] {
        MEM_REGION_NONE,
        MEM_REGION_IMEM,
        MEM_REGION_DMEM,
        MEM_REGION_MMIO,
        MEM_REGION_VGA_TEXT,
        MEM_REGION_VGA_FONT
    } t_mem_region;

    typedef enum logic [2:0] {
        WB_SEL_NONE,
        WB_SEL_ALU,
        WB_SEL_MEM,
        WB_SEL_PC_PLUS4,
        WB_SEL_CSR
    } t_wb_sel;

    typedef enum logic [2:0] {
        PC_SEL_PLUS4,
        PC_SEL_BRANCH,
        PC_SEL_JUMP,
        PC_SEL_TRAP,
        PC_SEL_MRET,
        PC_SEL_DEBUG_RESET
    } t_pc_sel;

    typedef enum logic [2:0] {
        CTRL_CLASS_ILLEGAL,
        CTRL_CLASS_ALU,
        CTRL_CLASS_LOAD,
        CTRL_CLASS_STORE,
        CTRL_CLASS_BRANCH,
        CTRL_CLASS_JUMP,
        CTRL_CLASS_SYSTEM
    } t_decode_class;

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
        logic [RV_XLEN-1:0]      imm;
        t_imm_sel                imm_sel;
        t_decode_class           decode_class;
        t_opcode                 opcode;
        logic [RV_INSN_W-1:0]    instruction;
    } t_decode_record;

    typedef struct packed {
        logic [RV_ADDR_W-1:0] pc_Q100H;
        logic                 valid_Q100H;
    } t_fetch_record;

    typedef struct packed {
        logic valid;
        logic stall;
        logic flush;
        logic kill;
    } t_pipeline_flow;

    // The branch target is computed by a dedicated execute-stage adder, not by the
    // ALU, so the select names the value it actually steers into the fetch PC.
    typedef struct packed {
        logic ready_Q100H;
        logic ready_Q101H;
        logic sel_next_pc_branch_target_Q102H;
        logic trap_redirect_Q102H;
        logic [RV_ADDR_W-1:0] redirect_pc_Q102H;
    } t_if_ctrl;

    typedef struct packed {
        logic [RV_ADDR_W-1:0] pc_Q101H;
        logic [RV_INSN_W-1:0] instruction_Q101H;
        logic                 valid_Q101H;
    } t_instruction_record;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] rd;
        logic [RV_REG_IDX_W-1:0] rs1;
        logic [RV_REG_IDX_W-1:0] rs2;
        logic                    uses_rs1;
        logic                    uses_rs2;
        t_imm_sel                imm_sel;

        // These fields let decode, execute, and DV observe the instruction class
        // without duplicating opcode/funct interpretation outside the decoder.
        t_decode_class           decode_class;
        t_opcode                 opcode;
        t_alu_sel                sel_alu_in1;
        t_alu_sel                sel_alu_in2;
        t_alu_op                 alu_op;
        t_branch_kind            branch_kind;
        t_mem_cmd                mem_cmd;
        t_mem_access_width       mem_width;
        t_wb_sel                 wb_sel;
        t_pc_sel                 pc_sel;
        logic                    reg_write_en;
        logic                    csr_en;
        t_csr_op                 csr_op;
        logic [11:0]             csr_addr;
        logic                    csr_imm_en;
        logic [4:0]              csr_imm;
        logic                    illegal_instruction;
        logic                    is_mret;
    } t_dec_ctrl;

    typedef struct packed {
        t_dec_ctrl               dec_ctrl_Q102H;
        logic [RV_ADDR_W-1:0]    pc_Q102H;
        logic [RV_INSN_W-1:0]    instruction_Q102H;
        logic [RV_XLEN-1:0]      rs1_data_Q102H;
        logic [RV_XLEN-1:0]      rs2_data_Q102H;
        logic [RV_XLEN-1:0]      imm_Q102H;
        logic                    valid_Q102H;
    } t_exe_payload;

    typedef struct packed {
        logic                    ready_Q102H;
        logic                    valid_Q102H;
        logic                    load_use_stall_Q102H;
        logic [RV_REG_IDX_W-1:0] rs1_Q102H;
        logic [RV_REG_IDX_W-1:0] rs2_Q102H;
        logic [RV_REG_IDX_W-1:0] rd_Q103H;
        logic [RV_REG_IDX_W-1:0] rd_Q104H;
        logic                    reg_write_en_Q103H;
        logic                    reg_write_en_Q104H;
        t_alu_sel                sel_alu_in1_Q102H;
        t_alu_sel                sel_alu_in2_Q102H;
        t_alu_op                 alu_op_Q102H;
        t_branch_kind            branch_kind_Q102H;
        t_mem_cmd                mem_cmd_Q102H;
        t_mem_access_width       mem_width_Q102H;
        logic                    is_jalr_Q102H;
        logic                    csr_en_Q102H;
        t_csr_op                 csr_op_Q102H;
        logic [11:0]             csr_addr_Q102H;
        logic                    csr_imm_en_Q102H;
        logic [4:0]              csr_imm_Q102H;
        logic                    illegal_instruction_Q102H;
        logic                    is_mret_Q102H;
    } t_exe_ctrl;

    typedef struct packed {
        logic [RV_XLEN-1:0]      alu_out_Q103H;
        logic [RV_XLEN-1:0]      dmem_wr_data_Q103H;
        logic [RV_ADDR_W-1:0]    branch_target_Q102H;
        logic                    branch_taken_Q102H;
        logic                    trap_Q102H;
        logic [RV_ADDR_W-1:0]    trap_pc_Q102H;
    } t_execute_result;

    typedef struct packed {
        logic                    ready_Q103H;
        t_wb_sel                 sel_wb_Q103H;
        logic                    dmem_wr_en_Q103H;
        logic                    dmem_rd_en_Q103H;
        logic [3:0]              dmem_byte_en_Q103H;
        logic                    dmem_sign_ext_Q103H;
    } t_ma_ctrl;

    typedef struct packed {
        t_mem_cmd                cmd;
        logic [RV_ADDR_W-1:0]    address;
        logic [RV_XLEN-1:0]      wr_data;
        logic [3:0]              byte_en;
        logic                    is_signed;
    } t_core2mem_req;

    typedef struct packed {
        logic [RV_XLEN-1:0]      rd_data;
        logic                    valid;
        logic                    error;
    } t_core2mem_resp;

    typedef struct packed {
        logic [RV_ADDR_W-1:0]    local_addr;
        logic [RV_ADDR_W-1:0]    word_offset;
        logic [3:0]              byte_en;
        logic [RV_XLEN-1:0]      wr_data;
    } t_mmio_access;

    // A region-local access after `rv_ls` has positioned the byte lanes. Every
    // memory or register block behind the load/store unit consumes this shape.
    typedef struct packed {
        logic                    rd_en;
        logic                    wr_en;
        logic [RV_ADDR_W-1:0]    word_idx;
        logic [3:0]              lane_wr_en;
        logic [RV_XLEN-1:0]      wr_word;
    } t_mem_word_req;

    typedef struct packed {
        t_mem_cmd                cmd;
        logic [RV_ADDR_W-1:0]    address;
        logic [RV_XLEN-1:0]      wr_data;
        logic [3:0]              byte_en;
    } t_mmio_req;

    typedef struct packed {
        logic [RV_XLEN-1:0]      rd_data;
        logic                    valid;
        logic                    error;
    } t_mmio_resp;

    typedef struct packed {
        logic [RV_REG_IDX_W-1:0] rd;
        logic [RV_XLEN-1:0]      data;
        logic                    valid;
    } t_reg_writeback;

    typedef struct packed {
        logic                    reg_write_en_Q104H;
        logic [RV_REG_IDX_W-1:0] rd_Q104H;
        logic [RV_XLEN-1:0]      wb_data_Q104H;
    } t_wb2rf_req;

    typedef struct packed {
        t_mem_cmd                cmd;
        logic [RV_ADDR_W-1:0]    address;
        logic [RV_XLEN-1:0]      wr_data;
        logic [3:0]              byte_en;
    } t_debug_mem_req;

    typedef struct packed {
        logic [7:0]              status;
        logic [RV_XLEN-1:0]      rd_data;
    } t_debug_mem_resp;

    parameter logic [7:0] DEBUG_MEM_STATUS_IDLE  = 8'h00;
    parameter logic [7:0] DEBUG_MEM_STATUS_DONE  = 8'h01;
    parameter logic [7:0] DEBUG_MEM_STATUS_ERROR = 8'h02;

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
        logic [3:0] r;
        logic [3:0] g;
        logic [3:0] b;
    } t_vga_color;

    typedef struct packed {
        logic [3:0] b;
        logic [3:0] g;
        logic       hs;
        logic [3:0] r;
        logic       vs;
    } t_vga_outputs;

    typedef struct packed {
        logic visible;
        logic hblank;
        logic vblank;
    } t_vga_status;

    typedef struct packed {
        logic [5:0][31:0] hex;
        logic [31:0]      ledr;
        logic [31:0]      vga_text_color;
        logic             ps2_enable;
    } t_mmio_regs;

    typedef struct packed {
        logic       frame_error;
        logic       parity_error;
        logic [7:0] scan_code;
    } t_ps2_fifo_entry;

    typedef struct packed {
        logic clear_fifo;
        logic clear_errors;
    } t_mmio_ps2_pulses;

    typedef struct packed {
        logic [7:0]                         rx_data;
        logic                               rx_ready;
        logic                               tx_ready;
        logic                               rx_full;
        logic                               tx_busy;
        logic [UART_TERMINAL_COUNT_W-1:0]  rx_count;
        logic                               rx_overflow_seen;
        logic                               rx_frame_error_seen;
        logic                               tx_overflow_seen;
        logic                               active;
    } t_uart_terminal_status;

    typedef struct packed {
        logic       rx_pop;
        logic       tx_push;
        logic [7:0] tx_data;
        logic       clear_rx;
        logic       clear_errors;
    } t_uart_terminal_req;

    typedef struct packed {
        t_ps2_fifo_entry rd_entry;
        logic       rd_valid;
        logic       fifo_empty;
        logic       fifo_full;
        logic [3:0] fifo_count;
        logic       overflow_seen;
        logic       parity_error_seen;
        logic       frame_error_seen;
        logic       error_seen;
    } t_mmio_ps2_status;

    // Control owns commit qualification; `rv_wb` consumes `retire_valid_Q104H`
    // rather than re-deriving whether the writeback payload is architectural.
    typedef struct packed {
        logic                    ready_Q104H;
        t_wb_sel                 sel_wb_Q104H;
        logic                    reg_write_en_Q104H;
        logic [RV_REG_IDX_W-1:0] rd_Q104H;
        logic                    retire_valid_Q104H;
        logic                    trap_Q104H;
        logic [RV_XLEN-1:0]      trap_cause_Q104H;
    } t_wb_ctrl;

    typedef struct packed {
        t_csr_op                 op;
        logic [11:0]             addr;
        logic [RV_XLEN-1:0]      wr_data;
        logic                    write_en;
    } t_csr_req;

    // Architectural CSR effect staged beside the instruction for retire-time
    // checking. `valid` also covers an illegal CSR address so diagnostics can
    // name the attempted address; `write` is set only for an accepted write.
    typedef struct packed {
        logic                    valid;
        logic                    write;
        logic [11:0]             addr;
        logic [RV_XLEN-1:0]      rd_data;
        logic [RV_XLEN-1:0]      wr_data;
    } t_csr_trace;

    typedef struct packed {
        logic [RV_XLEN-1:0]      mcycle;
        logic [RV_XLEN-1:0]      mcycleh;
        logic [RV_XLEN-1:0]      minstret;
        logic [RV_XLEN-1:0]      minstreth;
        logic [RV_XLEN-1:0]      mcountinhibit;
        logic [RV_XLEN-1:0]      frog_lfsr;
        logic [RV_XLEN-1:0]      mtvec;
        logic [RV_XLEN-1:0]      mscratch;
        logic [RV_XLEN-1:0]      mepc;
        logic [RV_XLEN-1:0]      mcause;
        logic [RV_XLEN-1:0]      mtval;
    } t_csr_state;

    typedef struct packed {
        logic                    illegal_instruction;
        logic                    exception;
        logic [RV_XLEN-1:0]      exception_cause;
        logic [RV_XLEN-1:0]      exception_value;
        logic                    mret;
        logic [RV_ADDR_W-1:0]    pc;
        logic [RV_INSN_W-1:0]    instruction;
    } t_csr_trap_req;

    typedef struct packed {
        logic [RV_XLEN-1:0]      rd_data;
        logic [RV_XLEN-1:0]      wr_data;
        logic                    illegal;
        logic                    trap;
        logic [RV_XLEN-1:0]      trap_cause;
        logic                    redirect;
        logic [RV_ADDR_W-1:0]    redirect_pc;
    } t_csr_resp;

    typedef struct packed {
        logic [RV_ADDR_W-1:0]    pc;
        logic [RV_INSN_W-1:0]    instruction;
        logic                    rf_write_en;
        logic [RV_REG_IDX_W-1:0] rf_rd;
        logic [RV_XLEN-1:0]      rf_data;
        logic                    mem_valid;
        logic                    mem_write;
        logic [RV_ADDR_W-1:0]    mem_addr;
        logic [RV_XLEN-1:0]      mem_wdata;
        logic [RV_XLEN-1:0]      mem_rdata;
        logic [3:0]              mem_byte_en;
        logic                    csr_valid;
        logic                    csr_write;
        logic [11:0]             csr_addr;
        logic [RV_XLEN-1:0]      csr_rdata;
        logic [RV_XLEN-1:0]      csr_wdata;
        logic                    trap;
        logic [RV_XLEN-1:0]      trap_cause;
    } t_retire;

    localparam t_mmio_regs MMIO_REGS_RESET_VALUE = '{
        vga_text_color: FROG_VGA_TEXT_COLOR_RESET,
        default:        '0
    };

    localparam t_csr_state CSR_STATE_RESET_VALUE = '{
        mcountinhibit: CSR_MCOUNTINHIBIT_RESET,
        frog_lfsr:     CSR_FROG_LFSR_RESET,
        mtvec:         CSR_MTVEC_RESET,
        mscratch:      CSR_MSCRATCH_RESET,
        default:       '0
    };

    function automatic logic mem_addr_in_region(
        input logic [RV_ADDR_W-1:0] address,
        input logic [RV_ADDR_W-1:0] base_addr,
        input logic [RV_ADDR_W-1:0] size_bytes
    );
        logic [RV_ADDR_W:0] region_limit;

        region_limit = {1'b0, base_addr} + {1'b0, size_bytes};

        return (address >= base_addr) && ({1'b0, address} < region_limit);
    endfunction

    // Priority decode: the VGA text/font windows sit inside the MMIO aperture,
    // so they must be matched before the remaining aperture becomes MMIO.
    function automatic t_mem_region mem_region_from_addr(
        input logic [RV_ADDR_W-1:0] address
    );
        if (mem_addr_in_region(address, FROG_DMEM_BASE_ADDR,
                               RV_ADDR_W'(FROG_DMEM_SIZE_BYTES))) begin
            return MEM_REGION_DMEM;
        end
        if (mem_addr_in_region(address, FROG_VGA_TEXT_BASE_ADDR,
                               RV_ADDR_W'(FROG_VGA_TEXT_SIZE_BYTES))) begin
            return MEM_REGION_VGA_TEXT;
        end
        if (mem_addr_in_region(address, FROG_VGA_FONT_BASE_ADDR,
                               RV_ADDR_W'(FROG_VGA_FONT_SIZE_BYTES))) begin
            return MEM_REGION_VGA_FONT;
        end
        if (mem_addr_in_region(address, FROG_MMIO_BASE_ADDR,
                               RV_ADDR_W'(FROG_MMIO_SIZE_BYTES))) begin
            return MEM_REGION_MMIO;
        end
        if (mem_addr_in_region(address, FROG_IMEM_BASE_ADDR,
                               RV_ADDR_W'(FROG_IMEM_SIZE_BYTES))) begin
            return MEM_REGION_IMEM;
        end
        return MEM_REGION_NONE;
    endfunction

    function automatic logic [RV_ADDR_W-1:0] mem_word_index(
        input logic [RV_ADDR_W-1:0] address,
        input logic [RV_ADDR_W-1:0] base_addr
    );
        return (address - base_addr) >> 2;
    endfunction

    // The three `mmio_*` helpers below are the shared load/store shaping used by
    // every region behind `rv_ls`, not only by the MMIO aperture.
    function automatic t_mmio_access mmio_access_from_req(
        input logic [RV_ADDR_W-1:0] address,
        input logic [RV_XLEN-1:0]   wr_data,
        input logic [3:0]           byte_en,
        input logic [RV_ADDR_W-1:0] base_addr
    );
        t_mmio_access access;

        access.local_addr = address - base_addr;
        access.word_offset = {access.local_addr[RV_ADDR_W-1:2], 2'b00};
        access.byte_en = byte_en << access.local_addr[1:0];

        unique case (byte_en)
            4'b0001,
            4'b0011: access.wr_data = wr_data << (access.local_addr[1:0] * 8);
            default: access.wr_data = wr_data;
        endcase

        return access;
    endfunction

    // Merge enabled byte lanes while preserving the current register lanes.
    function automatic logic [RV_XLEN-1:0] mmio_merge_word(
        input logic [RV_XLEN-1:0] current_word,
        input logic [RV_XLEN-1:0] wr_data,
        input logic [3:0]         byte_en
    );
        logic [RV_XLEN-1:0] merged_word;

        merged_word = current_word;
        if (byte_en[0]) merged_word[7:0] = wr_data[7:0];
        if (byte_en[1]) merged_word[15:8] = wr_data[15:8];
        if (byte_en[2]) merged_word[23:16] = wr_data[23:16];
        if (byte_en[3]) merged_word[31:24] = wr_data[31:24];

        return merged_word;
    endfunction

    function automatic logic [RV_XLEN-1:0] mmio_read_data_from_word(
        input logic [RV_XLEN-1:0] word,
        input t_mmio_access       access,
        input logic [3:0]         req_byte_en,
        input logic               is_signed
    );
        logic [RV_XLEN-1:0] aligned_word;
        logic [RV_XLEN-1:0] shifted_data;

        aligned_word = mmio_merge_word('0, word, access.byte_en);
        shifted_data = aligned_word >> (access.local_addr[1:0] * 8);

        unique case (req_byte_en)
            4'b0001: return is_signed ? {{24{shifted_data[7]}}, shifted_data[7:0]}
                                      : {24'b0, shifted_data[7:0]};
            4'b0011: return is_signed ? {{16{shifted_data[15]}}, shifted_data[15:0]}
                                      : {16'b0, shifted_data[15:0]};
            default: return shifted_data;
        endcase
    endfunction

    // Map the MMIO color index (IRGB) to the 4-bit-per-channel board output.
    function automatic t_vga_color vga_color_from_index(
        input logic [3:0] color_index
    );
        t_vga_color color;
        logic [3:0] active_level;
        logic [3:0] inactive_level;

        active_level = color_index[3] ? 4'hf : 4'ha;
        inactive_level = color_index[3] ? 4'h5 : 4'h0;
        color.r = color_index[2] ? active_level : inactive_level;
        color.g = color_index[1] ? active_level : inactive_level;
        color.b = color_index[0] ? active_level : inactive_level;

        return color;
    endfunction

endpackage
