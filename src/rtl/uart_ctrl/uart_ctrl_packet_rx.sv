`include "../common/macros.svh"

// Converts framed RX bytes into one typed UART command for uart_ctrl.
// It finds request SOF, collects the fixed header/address/data/byte-enable/
// burst fields, checks version/format/CRC, times out truncated packets, and
// emits either a decoded command or a side-effect-free error command.
module uart_ctrl_packet_rx
#(
    parameter int PACKET_TIMEOUT_CLKS = 4096
)
(
    input  logic           clk,
    input  logic           rst,
    input  logic           rx_valid,
    input  logic [7:0]     rx_data,
    input  logic           rx_frame_error,

    output logic           cmd_valid,
    output uart_ctrl_pkg::t_uart_ctrl_cmd cmd,
    output logic [15:0]    crc_error_count,
    output logic [15:0]    frame_error_count
);

    uart_ctrl_pkg::t_uart_ctrl_pkt_rx_state state;
    uart_ctrl_pkg::t_uart_ctrl_pkt_rx_state next_state;
    logic [3:0] byte_count;
    logic [3:0] next_byte_count;
    logic [uart_ctrl_pkg::UART_CTRL_PACKET_BYTES-1:0][7:0] packet_bytes;
    logic [uart_ctrl_pkg::UART_CTRL_PACKET_BYTES-1:0][7:0] next_packet_bytes;
    logic [15:0] running_crc;
    logic [15:0] next_running_crc;
    logic [15:0] next_crc_error_count;
    logic [15:0] next_frame_error_count;
    uart_ctrl_pkg::t_uart_ctrl_cmd next_cmd;
    logic next_cmd_valid;
    logic [15:0] received_crc;
    localparam int TIMEOUT_COUNT_W = $clog2(PACKET_TIMEOUT_CLKS + 1);
    logic [TIMEOUT_COUNT_W-1:0] packet_timeout_count;
    logic [TIMEOUT_COUNT_W-1:0] next_packet_timeout_count;

    assign received_crc = {rx_data, packet_bytes[14]};

    always_comb begin
        next_state = state;
        next_byte_count = byte_count;
        next_packet_bytes = packet_bytes;
        next_running_crc = running_crc;
        next_crc_error_count = crc_error_count;
        next_frame_error_count = frame_error_count;
        next_cmd = cmd;
        next_cmd_valid = 1'b0;
        next_packet_timeout_count = packet_timeout_count;

        if (rx_valid && rx_frame_error) begin
            if (frame_error_count != 16'hffff)
                next_frame_error_count = frame_error_count + 1'b1;
            next_state = uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE;
            next_byte_count = '0;
            next_running_crc = uart_ctrl_pkg::UART_CTRL_CRC16_INIT;
            next_packet_timeout_count = '0;
            if (state == uart_ctrl_pkg::UART_CTRL_PKT_RX_COLLECT) begin
                next_cmd = '0;
                next_cmd.opcode = uart_ctrl_pkg::uart_ctrl_opcode_from_byte(packet_bytes[2]);
                next_cmd.seq = packet_bytes[3];
                next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_MALFORMED;
                next_cmd_valid = 1'b1;
            end
        end else if (rx_valid) begin
            next_packet_timeout_count = '0;
            case (state)
                uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE: begin
                    if (rx_data == uart_ctrl_pkg::UART_CTRL_REQ_SOF) begin
                        next_packet_bytes = '0;
                        next_packet_bytes[0] = rx_data;
                        next_running_crc = uart_ctrl_pkg::uart_ctrl_crc16_byte(uart_ctrl_pkg::UART_CTRL_CRC16_INIT, rx_data);
                        next_byte_count = 4'd1;
                        next_state = uart_ctrl_pkg::UART_CTRL_PKT_RX_COLLECT;
                    end
                end
                uart_ctrl_pkg::UART_CTRL_PKT_RX_COLLECT: begin
                    next_packet_bytes[byte_count] = rx_data;
                    if (byte_count < uart_ctrl_pkg::UART_CTRL_CRC_BYTES)
                        next_running_crc = uart_ctrl_pkg::uart_ctrl_crc16_byte(running_crc, rx_data);

                    if (byte_count == uart_ctrl_pkg::UART_CTRL_PACKET_BYTES - 1) begin
                        next_cmd = '0;
                        next_cmd.opcode = uart_ctrl_pkg::uart_ctrl_opcode_from_byte(packet_bytes[2]);
                        next_cmd.seq = packet_bytes[3];
                        next_cmd.address = {packet_bytes[7], packet_bytes[6],
                                            packet_bytes[5], packet_bytes[4]};
                        next_cmd.data = {packet_bytes[11], packet_bytes[10],
                                         packet_bytes[9], packet_bytes[8]};
                        next_cmd.byte_en = packet_bytes[12][3:0];
                        next_cmd.burst_len = packet_bytes[13];
                        next_cmd.burst_last = packet_bytes[13] <= 8'd1;
                        next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_OK;

                        if (received_crc != running_crc) begin
                            next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_CRC_ERROR;
                            if (crc_error_count != 16'hffff)
                                next_crc_error_count = crc_error_count + 1'b1;
                        end else if (packet_bytes[1] != uart_ctrl_pkg::UART_CTRL_VERSION) begin
                            next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNSUPPORTED_VERSION;
                        end else if ((packet_bytes[12][7:4] != 4'h0) ||
                                     (packet_bytes[13] == 8'h00) ||
                                     (packet_bytes[13] > uart_ctrl_pkg::UART_CTRL_MAX_BURST_WORDS)) begin
                            next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_MALFORMED;
                        end
                        next_cmd_valid = 1'b1;
                        next_state = uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE;
                        next_byte_count = '0;
                        next_running_crc = uart_ctrl_pkg::UART_CTRL_CRC16_INIT;
                    end else begin
                        next_byte_count = byte_count + 1'b1;
                    end
                end
                default: next_state = uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE;
            endcase
        end else if (state == uart_ctrl_pkg::UART_CTRL_PKT_RX_COLLECT) begin
            if (packet_timeout_count == PACKET_TIMEOUT_CLKS - 1) begin
                next_cmd = '0;
                next_cmd.opcode = uart_ctrl_pkg::uart_ctrl_opcode_from_byte(packet_bytes[2]);
                next_cmd.seq = packet_bytes[3];
                next_cmd.status = uart_ctrl_pkg::UART_CTRL_STATUS_MALFORMED;
                next_cmd_valid = 1'b1;
                next_state = uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE;
                next_byte_count = '0;
                next_running_crc = uart_ctrl_pkg::UART_CTRL_CRC16_INIT;
                next_packet_timeout_count = '0;
            end else begin
                next_packet_timeout_count = packet_timeout_count + 1'b1;
            end
        end
    end

    `DFF_RST_VAL(state, next_state, clk, rst, uart_ctrl_pkg::UART_CTRL_PKT_RX_IDLE)
    `DFF_RST(byte_count, next_byte_count, clk, rst)
    `DFF_RST(packet_bytes, next_packet_bytes, clk, rst)
    `DFF_RST_VAL(running_crc, next_running_crc, clk, rst, uart_ctrl_pkg::UART_CTRL_CRC16_INIT)
    `DFF_RST(crc_error_count, next_crc_error_count, clk, rst)
    `DFF_RST(frame_error_count, next_frame_error_count, clk, rst)
    `DFF_RST(cmd, next_cmd, clk, rst)
    `DFF_RST(cmd_valid, next_cmd_valid, clk, rst)
    `DFF_RST(packet_timeout_count, next_packet_timeout_count, clk, rst)

    `FROG_ASSERT_KNOWN(uart_packet_cmd_valid_known, clk, rst, cmd_valid)
    `FROG_ASSERT(uart_packet_byte_count_range, clk, rst,
                 byte_count < uart_ctrl_pkg::UART_CTRL_PACKET_BYTES)
    `FROG_ASSERT(uart_packet_timeout_range, clk, rst,
                 packet_timeout_count < PACKET_TIMEOUT_CLKS)

endmodule
