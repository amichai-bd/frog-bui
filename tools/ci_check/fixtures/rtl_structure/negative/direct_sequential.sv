module direct_sequential (
    input logic clk,
    input logic value
);
    logic state;
    always_ff @(posedge clk) state <= value;
endmodule
