// Active-high asynchronous reset synchronizer.
//----------------------------------------------------------
// Assertion is asynchronous so KEY[0] takes effect immediately. Deassertion
// passes through two flops in the destination domain.
//----------------------------------------------------------

module rv_button_reset_sync (
    input  logic clk,
    input  logic async_reset,
    output logic rst
);

    logic reset_meta;

    // CDC exception: reset assertion must not wait for a destination clock;
    // the two stages make release synchronous to that clock.
    always_ff @(posedge clk or posedge async_reset) begin
        if (async_reset) begin
            reset_meta <= 1'b1;
            rst        <= 1'b1;
        end else begin
            reset_meta <= 1'b0;
            rst        <= reset_meta;
        end
    end

endmodule
