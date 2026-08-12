// Reset synchronizer used independently by each DE10-Lite clock domain.
//----------------------------------------------------------
// Assertion is asynchronous so KEY[0] takes effect immediately. Deassertion
// passes through two flops in the destination domain.
//----------------------------------------------------------

module rv_button_reset_sync (
    input  logic clk,
    input  logic async_reset,
    (* ASYNC_REG = "TRUE" *) output logic rst
);

    (* ASYNC_REG = "TRUE" *) logic reset_meta;

    // FROG_RTL_EXCEPTION: cdc - reset assertion is asynchronous while the
    // two-flop release is synchronized to this destination clock.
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
