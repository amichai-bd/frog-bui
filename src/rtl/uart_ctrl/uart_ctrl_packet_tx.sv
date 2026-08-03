`include "../common/macros.svh"

module uart_ctrl_packet_tx
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        start,
    input  logic [7:0]  status,
    input  logic [7:0]  seq,
    input  logic [31:0] address,
    input  logic [31:0] data,
    input  logic [3:0]  byte_en,
    input  logic [7:0]  burst_len,

    output logic        busy,
    output logic        uart_tx
);

    logic [UART_CTRL_PACKET_BYTES-1:0][7:0] packet_bytes;
    logic [UART_CTRL_CRC_BYTES-1:0][7:0] header_bytes;
    logic [3:0] byte_count;
    logic [3:0] next_byte_count;
    logic sending;
    logic next_sending;
    logic tx_ready;
    logic tx_valid;
    logic [15:0] response_crc;

    always_comb begin
        header_bytes = '0;
        header_bytes[0] = UART_CTRL_RESP_SOF;
        header_bytes[1] = UART_CTRL_VERSION;
        header_bytes[2] = status;
        header_bytes[3] = seq;
        header_bytes[4] = address[7:0];
        header_bytes[5] = address[15:8];
        header_bytes[6] = address[23:16];
        header_bytes[7] = address[31:24];
        header_bytes[8] = data[7:0];
        header_bytes[9] = data[15:8];
        header_bytes[10] = data[23:16];
        header_bytes[11] = data[31:24];
        header_bytes[12] = {4'h0, byte_en};
        header_bytes[13] = burst_len;
    end

    always_comb begin
        packet_bytes = '0;
        for (int byte_idx = 0; byte_idx < UART_CTRL_CRC_BYTES; byte_idx++)
            packet_bytes[byte_idx] = header_bytes[byte_idx];
        packet_bytes[14] = response_crc[7:0];
        packet_bytes[15] = response_crc[15:8];
    end

    always_comb begin
        response_crc = UART_CTRL_CRC16_INIT;
        for (int byte_idx = 0; byte_idx < UART_CTRL_CRC_BYTES; byte_idx++)
            response_crc = uart_ctrl_crc16_byte(response_crc, header_bytes[byte_idx]);
    end

    always_comb begin
        next_sending = sending;
        next_byte_count = byte_count;
        if (!sending && start) begin
            next_sending = 1'b1;
            next_byte_count = '0;
        end else if (sending && tx_ready) begin
            if (byte_count == UART_CTRL_PACKET_BYTES - 1) begin
                next_sending = 1'b0;
                next_byte_count = '0;
            end else begin
                next_byte_count = byte_count + 1'b1;
            end
        end
    end

    assign tx_valid = sending;
    assign busy = sending;

    uart_ctrl_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_uart_ctrl_tx (
        .clk       (clk),
        .rst       (rst),
        .tx_valid  (tx_valid),
        .tx_data   (packet_bytes[byte_count]),
        .tx_ready  (tx_ready),
        .uart_tx   (uart_tx)
    );

    `DFF_RST(sending, next_sending, clk, rst)
    `DFF_RST(byte_count, next_byte_count, clk, rst)
    `FROG_ASSERT_KNOWN(uart_packet_tx_busy_known, clk, rst, busy)

endmodule
