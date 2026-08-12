// Portable even-integer clock divider for the DE10-Lite VGA clock contract.
// Generates the derived clock and resets its counter/output asynchronously.

module frog_clock_divider #(
    parameter int DIVIDE_BY = 2
) (
    input  logic clk,
    input  logic rst,
    output logic clk_out
);

    localparam int HALF_PERIOD = DIVIDE_BY / 2;
    localparam int COUNT_W = (HALF_PERIOD <= 1) ? 1 : $clog2(HALF_PERIOD);

    logic [COUNT_W-1:0] count;

    // FROG_RTL_EXCEPTION: clock - derived-clock state cannot use an ordinary
    // single-clock sequential macro without changing the clock-generation role.
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            count   <= '0;
            clk_out <= 1'b0;
        end else if (count == HALF_PERIOD - 1) begin
            count   <= '0;
            clk_out <= ~clk_out;
        end else begin
            count <= count + 1'b1;
        end
    end

    // FROG_RTL_EXCEPTION: elaboration - parameter validation is simulation-only
    // and has no synthesized state or reset behavior.
    initial begin
        if ((DIVIDE_BY < 2) || ((DIVIDE_BY % 2) != 0))
            $error("frog_clock_divider DIVIDE_BY must be an even integer >= 2");
    end

endmodule
