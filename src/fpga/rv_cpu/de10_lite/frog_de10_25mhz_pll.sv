// Portable DE10-Lite 50 MHz to 25 MHz clock wrapper.
//----------------------------------------------------------
// Issue #31 fixes the wrapper interface and portable implementation. Issue #32
// may materialize a vendor PLL behind this same interface during Quartus flow.
//----------------------------------------------------------

module frog_de10_25mhz_pll (
    input  logic ref_clk_50MHz,
    input  logic rst,
    output logic clk_25MHz,
    output logic locked
);

    logic lock_meta;

    // Portable 25 MHz clock generation
    frog_clock_divider #(
        .DIVIDE_BY (2)
    ) u_frog_clock_divider (
        .clk      (ref_clk_50MHz),
        .rst      (rst),
        .clk_out  (clk_25MHz)
    );

    // FROG_RTL_EXCEPTION: clock - portable lock state follows the derived
    // clock wrapper and needs asynchronous reset behavior.
    always_ff @(posedge ref_clk_50MHz or posedge rst) begin
        if (rst) begin
            lock_meta <= 1'b0;
            locked    <= 1'b0;
        end else begin
            lock_meta <= 1'b1;
            locked    <= lock_meta;
        end
    end

endmodule
