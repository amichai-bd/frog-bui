module valid_module (
    input  logic                              clk,
    input  logic                              rst,
    input  fixture_pkg::t_fixture_data        value,
    output logic [fixture_pkg::FIXTURE_WIDTH-1:0] result
);
    logic [fixture_pkg::FIXTURE_WIDTH-1:0] storage [0:3];
    (* ASYNC_REG = "TRUE" *) logic input_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) logic input_sync_Q2H;
    logic child_result;

    fixture_child u_fixture_child (
        .value  (input_sync_Q2H),
        .result (child_result)
    );

    // FROG_RTL_EXCEPTION: fixture - models a documented synchronizer.
    always_ff @(posedge clk) begin
        if (rst) begin
            input_meta_Q1H <= 1'b0;
            input_sync_Q2H <= 1'b0;
        end else begin
            input_meta_Q1H <= value[0];
            input_sync_Q2H <= input_meta_Q1H;
        end
    end

    assign result = storage[0] | fixture_pkg::FIXTURE_WIDTH'(child_result);
endmodule
