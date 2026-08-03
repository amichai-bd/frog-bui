// Compares the passive monitor transaction with uart_ctrl_packet_rx output.
// It checks valid alignment and every public command field, producing
// actionable expected/actual diagnostics and independent pass/fail counts.
module uart_ctrl_checker
    import uart_ctrl_pkg::*;
(
    input  logic           clk,
    input  logic           rst,
    input  logic           expected_valid,
    input  t_uart_ctrl_cmd expected_cmd,
    input  logic           actual_valid,
    input  t_uart_ctrl_cmd actual_cmd,
    output logic [31:0]    pass_count,
    output logic [31:0]    fail_count
);

    always_ff @(posedge clk) begin
        if (rst) begin
            pass_count <= '0;
            fail_count <= '0;
        end else if (expected_valid || actual_valid) begin
            if (expected_valid && actual_valid && (actual_cmd == expected_cmd)) begin
                pass_count <= pass_count + 1'b1;
            end else begin
                fail_count <= fail_count + 1'b1;
                $error("UART checker mismatch valid=%0b/%0b opcode=%02h/%02h seq=%02h/%02h addr=%08h/%08h data=%08h/%08h be=%h/%h burst=%0d/%0d status=%02h/%02h",
                       actual_valid, expected_valid,
                       actual_cmd.opcode, expected_cmd.opcode,
                       actual_cmd.seq, expected_cmd.seq,
                       actual_cmd.address, expected_cmd.address,
                       actual_cmd.data, expected_cmd.data,
                       actual_cmd.byte_en, expected_cmd.byte_en,
                       actual_cmd.burst_len, expected_cmd.burst_len,
                       actual_cmd.status, expected_cmd.status);
            end
        end
    end

endmodule
