// PS/2 serial keyboard receiver
//----------------------------------------------------------
// 1. Synchronize the asynchronous PS/2 pins into clk.
// 2. Sample one frame bit on each synchronized falling clock edge.
// 3. Publish the falling edge and scan-code/frame diagnostics.
//----------------------------------------------------------

`include "../common/macros.svh"

module ps2_keyboard_rx (
    input  logic       clk,
    input  logic       rst,
    input  logic       enable,
    input  logic       ps2_clk,
    input  logic       ps2_data,

    output logic [7:0] scan_code,
    output logic       scan_code_valid,
    output logic       parity_error,
    output logic       frame_error,
    output logic       clock_falling,
    output logic [3:0] bit_count
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    (* ASYNC_REG = "TRUE" *) logic ps2_clk_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) logic ps2_clk_sync_Q2H;
    logic ps2_clk_previous_Q3H;
    (* ASYNC_REG = "TRUE" *) logic ps2_data_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) logic ps2_data_sync_Q2H;
    logic       ps2_clk_falling;
    logic [7:0] shift_data;
    logic       parity_bit;

    logic [3:0] next_bit_count;
    logic [7:0] next_shift_data;
    logic       next_parity_bit;
    logic [7:0] next_scan_code;
    logic       next_scan_code_valid;
    logic       next_parity_error;
    logic       next_frame_error;

    assign ps2_clk_falling = ps2_clk_previous_Q3H && !ps2_clk_sync_Q2H;
    assign clock_falling = ps2_clk_falling;

    //----------------------------------------------------------
    // Frame decode
    //----------------------------------------------------------

    always_comb begin
        next_bit_count = bit_count;
        next_shift_data = shift_data;
        next_parity_bit = parity_bit;
        next_scan_code = scan_code;
        next_scan_code_valid = 1'b0;
        next_parity_error = 1'b0;
        next_frame_error = 1'b0;

        if (!enable) begin
            next_bit_count = '0;
            next_shift_data = '0;
            next_parity_bit = 1'b0;
        end else if (ps2_clk_falling) begin
            unique case (bit_count)
                4'd0: begin
                    if (!ps2_data_sync_Q2H) begin
                        next_bit_count = 4'd1;
                    end else begin
                        next_frame_error = 1'b1;
                    end
                end
                4'd1, 4'd2, 4'd3, 4'd4,
                4'd5, 4'd6, 4'd7, 4'd8: begin
                    next_shift_data[bit_count - 1'b1] = ps2_data_sync_Q2H;
                    next_bit_count = bit_count + 1'b1;
                end
                4'd9: begin
                    next_parity_bit = ps2_data_sync_Q2H;
                    next_bit_count = 4'd10;
                end
                4'd10: begin
                    next_scan_code = shift_data;
                    next_scan_code_valid = 1'b1;
                    next_parity_error = (^{shift_data, parity_bit}) != 1'b1;
                    next_frame_error = !ps2_data_sync_Q2H;
                    next_bit_count = '0;
                end
                default: begin
                    next_bit_count = '0;
                    next_shift_data = '0;
                    next_parity_bit = 1'b0;
                    next_frame_error = 1'b1;
                end
            endcase
        end
    end

    //----------------------------------------------------------
    // Synchronizers and receiver state
    //----------------------------------------------------------

    // FROG_RTL_EXCEPTION: cdc - asynchronous PS/2 pins use direct two-flop
    // synchronizers; the retained Q3H clock sample supplies edge detection.
    always_ff @(posedge clk) begin
        if (rst) begin
            ps2_clk_meta_Q1H <= 1'b1;
            ps2_clk_sync_Q2H <= 1'b1;
            ps2_clk_previous_Q3H <= 1'b1;
            ps2_data_meta_Q1H <= 1'b1;
            ps2_data_sync_Q2H <= 1'b1;
        end else begin
            ps2_clk_meta_Q1H <= ps2_clk;
            ps2_clk_sync_Q2H <= ps2_clk_meta_Q1H;
            ps2_clk_previous_Q3H <= ps2_clk_sync_Q2H;
            ps2_data_meta_Q1H <= ps2_data;
            ps2_data_sync_Q2H <= ps2_data_meta_Q1H;
        end
    end

    `DFF_RST(bit_count, next_bit_count, clk, rst)
    `DFF_RST(shift_data, next_shift_data, clk, rst)
    `DFF_RST(parity_bit, next_parity_bit, clk, rst)
    `DFF_RST(scan_code, next_scan_code, clk, rst)
    `DFF_RST(scan_code_valid, next_scan_code_valid, clk, rst)
    `DFF_RST(parity_error, next_parity_error, clk, rst)
    `DFF_RST(frame_error, next_frame_error, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(ps2_rx_bit_count_range, clk, rst, bit_count <= 4'd10)
    `FROG_ASSERT_KNOWN(ps2_rx_outputs_known, clk, rst,
                       {clock_falling, scan_code_valid, parity_error,
                        frame_error, scan_code})
    `FROG_ASSERT(ps2_rx_valid_after_complete_frame, clk, rst,
                 scan_code_valid |-> (bit_count == 4'd0))

endmodule
