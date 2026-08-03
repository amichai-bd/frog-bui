module uart_ctrl_checker
    import uart_ctrl_pkg::*;
(
    input  logic              clk,
    input  logic              rst,
    input  logic              check_en,
    input  t_uart_ctrl_opcode expected_opcode,
    input  logic [7:0]        expected_seq,
    input  logic [31:0]       expected_address,
    input  logic [31:0]       expected_data,
    input  logic [3:0]        expected_byte_en,
    input  logic [7:0]        expected_burst_len,
    input  t_uart_ctrl_status expected_status,
    input  logic              cmd_valid,
    input  t_uart_ctrl_cmd    cmd,
    output logic [31:0]       pass_count,
    output logic [31:0]       fail_count
);

    always_ff @(posedge clk) begin
        if (rst) begin
            pass_count <= '0;
            fail_count <= '0;
        end else if (cmd_valid && check_en) begin
            if ((cmd.opcode == expected_opcode) &&
                (cmd.seq == expected_seq) &&
                (cmd.address == expected_address) &&
                (cmd.data == expected_data) &&
                (cmd.byte_en == expected_byte_en) &&
                (cmd.burst_len == expected_burst_len) &&
                (cmd.status == expected_status)) begin
                pass_count <= pass_count + 1'b1;
            end else begin
                fail_count <= fail_count + 1'b1;
                $error("UART checker mismatch opcode=%02h/%02h seq=%02h/%02h addr=%08h/%08h data=%08h/%08h be=%h/%h burst=%0d/%0d status=%02h/%02h",
                       cmd.opcode, expected_opcode, cmd.seq, expected_seq,
                       cmd.address, expected_address, cmd.data, expected_data,
                       cmd.byte_en, expected_byte_en, cmd.burst_len,
                       expected_burst_len, cmd.status, expected_status);
            end
        end
    end

endmodule
