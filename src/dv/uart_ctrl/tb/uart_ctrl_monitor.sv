module uart_ctrl_monitor
    import uart_ctrl_pkg::*;
(
    input  logic           clk,
    input  logic           rst,
    input  logic           cmd_valid,
    input  t_uart_ctrl_cmd cmd,
    output logic [31:0]    observed_count,
    output t_uart_ctrl_cmd last_cmd
);

    always_ff @(posedge clk) begin
        if (rst) begin
            observed_count <= '0;
            last_cmd <= '0;
        end else if (cmd_valid) begin
            observed_count <= observed_count + 1'b1;
            last_cmd <= cmd;
        end
    end

endmodule
