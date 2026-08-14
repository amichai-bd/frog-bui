module bad_cdc (
    input logic clk,
    input logic async_value
);
    logic async_value_meta_Q1H;
    logic async_value_sync_Q2H;

    // FROG_RTL_EXCEPTION: fixture - deliberately malformed CDC pair.
    always_ff @(posedge clk) begin
        async_value_meta_Q1H <= async_value;
        async_value_sync_Q2H <= !async_value_meta_Q1H;
    end
endmodule
