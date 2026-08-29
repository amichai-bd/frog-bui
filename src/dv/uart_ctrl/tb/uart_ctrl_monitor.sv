// Passive UART packet monitor used by the directed smoke test.
// It independently reconstructs expected commands from the raw RX byte stream,
// including a DV-owned CRC calculation, without sampling DUT decoded fields.
module uart_ctrl_monitor
    import uart_ctrl_pkg::*;
#(
    parameter int PACKET_TIMEOUT_CLKS = 64
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           rx_valid,
    input  logic [7:0]     rx_data,
    input  logic           rx_frame_error,
    output logic           expected_valid,
    output t_uart_ctrl_cmd expected_cmd,
    output logic [31:0]    observed_count
);

    logic collecting;
    logic [3:0] byte_count;
    logic [15:0] timeout_count;
    logic [15:0] crc;
    logic [15:0] received_crc;
    logic [15:0][7:0] bytes;

    function automatic logic [15:0] dv_crc16_byte(
        input logic [15:0] current_crc,
        input logic [7:0] data
    );
        logic [15:0] next_crc;
        next_crc = current_crc ^ {data, 8'h00};
        for (int bit_idx = 0; bit_idx < 8; bit_idx++)
            next_crc = next_crc[15] ?
                       (next_crc << 1) ^ 16'h1021 : (next_crc << 1);
        return next_crc;
    endfunction

    function automatic t_uart_ctrl_opcode dv_decode_opcode(input logic [7:0] value);
        case (value)
            8'h00: return UART_CTRL_CMD_READ;
            8'h01: return UART_CTRL_CMD_WRITE;
            8'h02: return UART_CTRL_CMD_READ_BURST;
            8'h03: return UART_CTRL_CMD_WRITE_BURST;
            8'h10: return UART_CTRL_CMD_HALT;
            8'h11: return UART_CTRL_CMD_RESET_PC;
            8'h12: return UART_CTRL_CMD_RESUME;
            8'h13: return UART_CTRL_CMD_LOAD_IMAGE;
            8'h20: return UART_CTRL_CMD_APPLICATION_INPUT;
            8'h21: return UART_CTRL_CMD_PS2_INPUT;
            8'h7f: return UART_CTRL_CMD_PING;
            default: return UART_CTRL_CMD_RESERVED;
        endcase
    endfunction

    task automatic publish_expected(
        input t_uart_ctrl_status status,
        input logic complete_packet
    );
        expected_cmd <= '0;
        expected_cmd.opcode <= dv_decode_opcode(bytes[2]);
        expected_cmd.seq <= bytes[3];
        if (complete_packet) begin
            expected_cmd.address <= {bytes[7], bytes[6], bytes[5], bytes[4]};
            expected_cmd.data <= {bytes[11], bytes[10], bytes[9], bytes[8]};
            expected_cmd.byte_en <= bytes[12][3:0];
            expected_cmd.burst_len <= bytes[13];
            expected_cmd.burst_last <= bytes[13] <= 8'd1;
        end
        expected_cmd.status <= status;
        expected_valid <= 1'b1;
        observed_count <= observed_count + 1'b1;
    endtask

    always_ff @(posedge clk) begin
        expected_valid <= 1'b0;
        if (rst) begin
            collecting <= 1'b0;
            byte_count <= '0;
            timeout_count <= '0;
            crc <= 16'hffff;
            bytes <= '0;
            expected_cmd <= '0;
            expected_valid <= 1'b0;
            observed_count <= '0;
        end else if (rx_valid && rx_frame_error) begin
            if (collecting)
                publish_expected(UART_CTRL_STATUS_MALFORMED, 1'b0);
            collecting <= 1'b0;
            byte_count <= '0;
            timeout_count <= '0;
            crc <= 16'hffff;
        end else if (rx_valid) begin
            timeout_count <= '0;
            if (!collecting) begin
                if (rx_data == 8'ha5) begin
                    bytes <= '0;
                    bytes[0] <= rx_data;
                    crc <= dv_crc16_byte(16'hffff, rx_data);
                    byte_count <= 4'd1;
                    collecting <= 1'b1;
                end
            end else begin
                bytes[byte_count] <= rx_data;
                if (byte_count < 4'd14) crc <= dv_crc16_byte(crc, rx_data);
                if (byte_count == 4'd15) begin
                    received_crc = {rx_data, bytes[14]};
                    if (received_crc != crc)
                        publish_expected(UART_CTRL_STATUS_CRC_ERROR, 1'b1);
                    else if (bytes[1] != 8'h01)
                        publish_expected(UART_CTRL_STATUS_UNSUPPORTED_VERSION, 1'b1);
                    else if ((bytes[12][7:4] != 4'h0) ||
                             (bytes[13] == 8'h00) || (bytes[13] > 8'd16))
                        publish_expected(UART_CTRL_STATUS_MALFORMED, 1'b1);
                    else
                        publish_expected(UART_CTRL_STATUS_OK, 1'b1);
                    collecting <= 1'b0;
                    byte_count <= '0;
                    crc <= 16'hffff;
                end else begin
                    byte_count <= byte_count + 1'b1;
                end
            end
        end else if (collecting) begin
            if (timeout_count == PACKET_TIMEOUT_CLKS - 1) begin
                publish_expected(UART_CTRL_STATUS_MALFORMED, 1'b0);
                collecting <= 1'b0;
                byte_count <= '0;
                timeout_count <= '0;
                crc <= 16'hffff;
            end else begin
                timeout_count <= timeout_count + 1'b1;
            end
        end
    end

endmodule
