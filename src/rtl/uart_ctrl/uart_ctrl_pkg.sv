// FROG UART/debug protocol package.
// Defines the fixed wire layout, typed commands/responses, state encodings,
// CRC helper, and byte-enable helpers shared by UART RTL and DV.

package uart_ctrl_pkg;

    parameter int UART_CTRL_BYTE_W = 8;
    parameter int UART_CTRL_SEQ_W = 8;
    parameter int UART_CTRL_ADDR_W = 32;
    parameter int UART_CTRL_DATA_W = 32;
    parameter int UART_CTRL_BYTE_EN_W = 4;
    parameter int UART_CTRL_BURST_LEN_W = 8;
    parameter int UART_CTRL_CRC_W = 16;
    parameter logic [UART_CTRL_BYTE_W-1:0] UART_CTRL_REQ_SOF  = 8'ha5;
    parameter logic [UART_CTRL_BYTE_W-1:0] UART_CTRL_RESP_SOF = 8'h5a;
    parameter logic [UART_CTRL_BYTE_W-1:0] UART_CTRL_VERSION  = 8'h01;
    parameter int UART_CTRL_PACKET_BYTES = 16;
    parameter int UART_CTRL_CRC_BYTES = 14;
    parameter int UART_CTRL_MAX_BURST_WORDS = 16;
    parameter logic [UART_CTRL_CRC_W-1:0] UART_CTRL_CRC16_INIT = 16'hffff;
    parameter logic [UART_CTRL_CRC_W-1:0] UART_CTRL_CRC16_POLY = 16'h1021;
    parameter logic [UART_CTRL_CRC_W-1:0] UART_CTRL_CRC16_XOR_OUT = 16'h0000;

    typedef enum logic [7:0] {
        UART_CTRL_CMD_READ        = 8'h00,
        UART_CTRL_CMD_WRITE       = 8'h01,
        UART_CTRL_CMD_READ_BURST  = 8'h02,
        UART_CTRL_CMD_WRITE_BURST = 8'h03,
        UART_CTRL_CMD_HALT        = 8'h10,
        UART_CTRL_CMD_RESET_PC    = 8'h11,
        UART_CTRL_CMD_RESUME      = 8'h12,
        UART_CTRL_CMD_LOAD_IMAGE  = 8'h13,
        UART_CTRL_CMD_APPLICATION_INPUT = 8'h20,
        UART_CTRL_CMD_PS2_INPUT   = 8'h21,
        UART_CTRL_CMD_PING        = 8'h7f,
        UART_CTRL_CMD_RESERVED    = 8'hff
    } t_uart_ctrl_opcode;

    typedef enum logic [7:0] {
        UART_CTRL_STATUS_OK                  = 8'h00,
        UART_CTRL_STATUS_MALFORMED           = 8'h01,
        UART_CTRL_STATUS_UNSUPPORTED_VERSION = 8'h02,
        UART_CTRL_STATUS_UNKNOWN_OPCODE      = 8'h03,
        UART_CTRL_STATUS_MISALIGNED_ADDR     = 8'h04,
        UART_CTRL_STATUS_DECODE_MISS         = 8'h05,
        UART_CTRL_STATUS_READ_ONLY_WRITE     = 8'h06,
        UART_CTRL_STATUS_ILLEGAL_BYTE_EN     = 8'h07,
        UART_CTRL_STATUS_CRC_ERROR           = 8'h08,
        UART_CTRL_STATUS_BUSY                = 8'h09,
        UART_CTRL_STATUS_HALT_REQUIRED       = 8'h0a,
        UART_CTRL_STATUS_MEMORY_ERROR        = 8'h0b
    } t_uart_ctrl_status;

    typedef enum logic [1:0] {
        UART_CTRL_RX_IDLE,
        UART_CTRL_RX_START,
        UART_CTRL_RX_DATA,
        UART_CTRL_RX_STOP
    } t_uart_ctrl_rx_state;

    typedef enum logic [1:0] {
        UART_CTRL_TX_IDLE,
        UART_CTRL_TX_START,
        UART_CTRL_TX_DATA,
        UART_CTRL_TX_STOP
    } t_uart_ctrl_tx_state;

    typedef enum logic {
        UART_CTRL_PKT_RX_IDLE,
        UART_CTRL_PKT_RX_COLLECT
    } t_uart_ctrl_pkt_rx_state;

    typedef enum logic [2:0] {
        UART_CTRL_IDLE,
        UART_CTRL_WAIT_MMIO,
        UART_CTRL_WAIT_DEBUG,
        UART_CTRL_WAIT_APPLICATION_INPUT,
        UART_CTRL_WAIT_PS2_INPUT,
        UART_CTRL_SEND_RESPONSE,
        UART_CTRL_WAIT_RESPONSE_TX
    } t_uart_ctrl_state;

    typedef enum logic [2:0] {
        UART_DEBUG_IDLE,
        UART_DEBUG_WAIT_HALT,
        UART_DEBUG_ISSUE_MEMORY,
        UART_DEBUG_WAIT_MEMORY,
        UART_DEBUG_RESPOND
    } t_uart_debug_state;

    typedef enum logic {
        UART_CTRL_MMIO_READ,
        UART_CTRL_MMIO_WRITE
    } t_uart_ctrl_mmio_opcode;

    typedef struct packed {
        t_uart_ctrl_opcode opcode;
        logic [UART_CTRL_SEQ_W-1:0]       seq;
        logic [UART_CTRL_ADDR_W-1:0]      address;
        logic [UART_CTRL_DATA_W-1:0]      data;
        logic [UART_CTRL_BYTE_EN_W-1:0]   byte_en;
        logic [UART_CTRL_BURST_LEN_W-1:0] burst_len;
        t_uart_ctrl_status status;
        logic              burst_last;
    } t_uart_ctrl_cmd;

    typedef struct packed {
        t_uart_ctrl_status status;
        logic [UART_CTRL_SEQ_W-1:0]       seq;
        logic [UART_CTRL_ADDR_W-1:0]      address;
        logic [UART_CTRL_DATA_W-1:0]      data;
        logic [UART_CTRL_BYTE_EN_W-1:0]   byte_en;
        logic [UART_CTRL_BURST_LEN_W-1:0] burst_len;
    } t_uart_ctrl_resp;

    typedef struct packed {
        t_uart_ctrl_mmio_opcode opcode;
        logic [UART_CTRL_ADDR_W-1:0]    address;
        logic [UART_CTRL_DATA_W-1:0]    wr_data;
        logic [UART_CTRL_BYTE_EN_W-1:0] byte_en;
    } t_uart_ctrl_mmio_req;

    typedef struct packed {
        logic              ready;
        t_uart_ctrl_status status;
        logic [UART_CTRL_DATA_W-1:0] rd_data;
    } t_uart_ctrl_mmio_resp;

    typedef struct packed {
        t_uart_ctrl_opcode opcode;
        logic [UART_CTRL_ADDR_W-1:0]      address;
        logic [UART_CTRL_DATA_W-1:0]      data;
        logic [UART_CTRL_BYTE_EN_W-1:0]   byte_en;
        logic [UART_CTRL_BURST_LEN_W-1:0] burst_len;
    } t_uart_ctrl_debug_req;

    typedef struct packed {
        logic              ready;
        t_uart_ctrl_status status;
        logic [UART_CTRL_DATA_W-1:0] data;
    } t_uart_ctrl_debug_resp;

    typedef struct packed {
        logic [UART_CTRL_DATA_W-1:0]    data;
        logic [UART_CTRL_BYTE_EN_W-1:0] byte_en;
    } t_uart_ctrl_application_input_req;

    typedef struct packed {
        logic              ready;
        t_uart_ctrl_status status;
        logic [UART_CTRL_DATA_W-1:0] data;
    } t_uart_ctrl_application_input_resp;

    function automatic t_uart_ctrl_opcode uart_ctrl_opcode_from_byte(
        input logic [UART_CTRL_BYTE_W-1:0] opcode_byte
    );
        case (opcode_byte)
            UART_CTRL_CMD_READ:        return UART_CTRL_CMD_READ;
            UART_CTRL_CMD_WRITE:       return UART_CTRL_CMD_WRITE;
            UART_CTRL_CMD_READ_BURST:  return UART_CTRL_CMD_READ_BURST;
            UART_CTRL_CMD_WRITE_BURST: return UART_CTRL_CMD_WRITE_BURST;
            UART_CTRL_CMD_HALT:        return UART_CTRL_CMD_HALT;
            UART_CTRL_CMD_RESET_PC:    return UART_CTRL_CMD_RESET_PC;
            UART_CTRL_CMD_RESUME:      return UART_CTRL_CMD_RESUME;
            UART_CTRL_CMD_LOAD_IMAGE:  return UART_CTRL_CMD_LOAD_IMAGE;
            UART_CTRL_CMD_APPLICATION_INPUT: return UART_CTRL_CMD_APPLICATION_INPUT;
            UART_CTRL_CMD_PS2_INPUT:   return UART_CTRL_CMD_PS2_INPUT;
            UART_CTRL_CMD_PING:        return UART_CTRL_CMD_PING;
            default:                   return UART_CTRL_CMD_RESERVED;
        endcase
    endfunction

    function automatic logic [15:0] uart_ctrl_crc16_byte(
        input logic [15:0] crc,
        input logic [7:0] data
    );
        logic [15:0] next_crc;
        next_crc = crc ^ {data, 8'h00};
        for (int bit_idx = 0; bit_idx < 8; bit_idx++) begin
            next_crc = next_crc[15] ?
                       (next_crc << 1) ^ UART_CTRL_CRC16_POLY :
                       (next_crc << 1);
        end
        return next_crc;
    endfunction

    function automatic logic uart_ctrl_byte_en_legal(input logic [3:0] byte_en);
        return byte_en == 4'b0001 ||
               byte_en == 4'b0010 ||
               byte_en == 4'b0100 ||
               byte_en == 4'b1000 ||
               byte_en == 4'b0011 ||
               byte_en == 4'b1100 ||
               byte_en == 4'b1111;
    endfunction

    function automatic logic uart_ctrl_application_input_byte_en_legal(
        input logic [3:0] byte_en
    );
        return byte_en == 4'b0001 ||
               byte_en == 4'b0011 ||
               byte_en == 4'b0111 ||
               byte_en == 4'b1111;
    endfunction

    function automatic logic [31:0] uart_ctrl_merge_word(
        input logic [31:0] old_word,
        input logic [31:0] new_word,
        input logic [3:0] byte_en
    );
        logic [31:0] merged_word;
        merged_word = old_word;
        for (int lane = 0; lane < 4; lane++) begin
            if (byte_en[lane])
                merged_word[lane * 8 +: 8] = new_word[lane * 8 +: 8];
        end
        return merged_word;
    endfunction

endpackage
