// Compares the passive monitor transaction with uart_ctrl_packet_rx output.
// It checks valid alignment and every public command field, producing
// actionable expected/actual diagnostics and independent pass/fail counts.
module uart_ctrl_checker
    import uart_ctrl_pkg::*;
(
    input  logic           clk,
    input  logic           rst,
    input  logic           expected_valid,
    input  wire t_uart_ctrl_cmd expected_cmd,
    input  logic           actual_valid,
    input  wire t_uart_ctrl_cmd actual_cmd,
    output logic [31:0]    pass_count,
    output logic [31:0]    fail_count
);

    always_ff @(posedge clk) begin
        if (rst) begin
            pass_count <= '0;
            fail_count <= '0;
        end else if ((expected_valid !== 1'b0) || (actual_valid !== 1'b0)) begin
            if (!$isunknown({expected_valid, actual_valid,
                             expected_cmd, actual_cmd}) &&
                (expected_valid === 1'b1) && (actual_valid === 1'b1) &&
                (actual_cmd.opcode === expected_cmd.opcode) &&
                (actual_cmd.seq === expected_cmd.seq) &&
                (actual_cmd.address === expected_cmd.address) &&
                (actual_cmd.data === expected_cmd.data) &&
                (actual_cmd.byte_en === expected_cmd.byte_en) &&
                (actual_cmd.burst_len === expected_cmd.burst_len) &&
                (actual_cmd.status === expected_cmd.status) &&
                (actual_cmd.burst_last === expected_cmd.burst_last)) begin
                pass_count <= pass_count + 1'b1;
            end else begin
                fail_count <= fail_count + 1'b1;
                $fatal(1, "UART checker mismatch actual/expected: valid=%b/%b opcode=%h/%h seq=%h/%h address=%h/%h data=%h/%h byte_en=%b/%b burst_len=%h/%h status=%h/%h burst_last=%b/%b raw=%b/%b",
                       actual_valid, expected_valid,
                       actual_cmd.opcode, expected_cmd.opcode,
                       actual_cmd.seq, expected_cmd.seq,
                       actual_cmd.address, expected_cmd.address,
                       actual_cmd.data, expected_cmd.data,
                       actual_cmd.byte_en, expected_cmd.byte_en,
                       actual_cmd.burst_len, expected_cmd.burst_len,
                       actual_cmd.status, expected_cmd.status,
                       actual_cmd.burst_last, expected_cmd.burst_last,
                       actual_cmd, expected_cmd);
            end
        end
    end

endmodule
