`include "../common/macros.svh"

// CPU-visible polling UART terminal.
//
// The board wrapper selects this byte stream explicitly instead of mixing raw
// application bytes with uart_ctrl debug packets. RX is buffered so the CPU may
// continue executing between polls; TX accepts one byte whenever tx_ready is
// asserted. Switching away from terminal mode resets this complete endpoint.
module uart_terminal
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic                          clk,
    input  logic                          rst,
    input  logic                          active,
    input  logic                          uart_rx,
    input  rv_pkg::t_uart_terminal_req    request,

    output rv_pkg::t_uart_terminal_status status,
    output logic                          uart_tx
);

    localparam int FIFO_PTR_W = $clog2(rv_pkg::UART_TERMINAL_FIFO_DEPTH);

    logic terminal_rst;
    logic rx_valid;
    logic [7:0] rx_data;
    logic rx_frame_error;
    logic tx_ready;
    logic tx_valid;
    logic [7:0] fifo [0:rv_pkg::UART_TERMINAL_FIFO_DEPTH-1];
    logic [7:0] next_fifo [0:rv_pkg::UART_TERMINAL_FIFO_DEPTH-1];
    logic [FIFO_PTR_W-1:0] rd_ptr;
    logic [FIFO_PTR_W-1:0] next_rd_ptr;
    logic [FIFO_PTR_W-1:0] wr_ptr;
    logic [FIFO_PTR_W-1:0] next_wr_ptr;
    logic [rv_pkg::UART_TERMINAL_COUNT_W-1:0] fifo_count;
    logic [rv_pkg::UART_TERMINAL_COUNT_W-1:0] next_fifo_count;
    logic rx_overflow_seen;
    logic next_rx_overflow_seen;
    logic rx_frame_error_seen;
    logic next_rx_frame_error_seen;
    logic tx_overflow_seen;
    logic next_tx_overflow_seen;
    logic pop_accepted;
    logic push_requested;
    logic push_accepted;
    logic tx_accepted;

    assign terminal_rst = rst || !active;
    assign pop_accepted = request.rx_pop && (fifo_count != '0);
    assign push_requested = rx_valid && !rx_frame_error;
    assign push_accepted = push_requested &&
                           ((fifo_count < rv_pkg::UART_TERMINAL_FIFO_DEPTH) ||
                            pop_accepted);
    assign tx_accepted = request.tx_push && tx_ready && active;
    assign tx_valid = tx_accepted;

    assign status.rx_data = (fifo_count != '0) ? fifo[rd_ptr] : '0;
    assign status.rx_ready = active && (fifo_count != '0);
    assign status.tx_ready = active && tx_ready;
    assign status.rx_full = active &&
                            (fifo_count == rv_pkg::UART_TERMINAL_FIFO_DEPTH);
    assign status.tx_busy = active && !tx_ready;
    assign status.rx_count = active ? fifo_count : '0;
    assign status.rx_overflow_seen = active && rx_overflow_seen;
    assign status.rx_frame_error_seen = active && rx_frame_error_seen;
    assign status.tx_overflow_seen = active && tx_overflow_seen;
    assign status.active = active;

    uart_ctrl_rx #(
        .CLKS_PER_BIT (CLKS_PER_BIT)
    ) u_uart_ctrl_rx_terminal (
        .clk             (clk),
        .rst             (terminal_rst),
        .uart_rx         (uart_rx),
        .rx_valid        (rx_valid),
        .rx_data         (rx_data),
        .rx_frame_error  (rx_frame_error)
    );

    uart_ctrl_tx #(
        .CLKS_PER_BIT (CLKS_PER_BIT)
    ) u_uart_ctrl_tx_terminal (
        .clk       (clk),
        .rst       (terminal_rst),
        .tx_valid  (tx_valid),
        .tx_data   (request.tx_data),
        .tx_ready  (tx_ready),
        .uart_tx   (uart_tx)
    );

    always_comb begin
        next_fifo = fifo;
        next_rd_ptr = rd_ptr;
        next_wr_ptr = wr_ptr;
        next_fifo_count = fifo_count;
        next_rx_overflow_seen = rx_overflow_seen;
        next_rx_frame_error_seen = rx_frame_error_seen;
        next_tx_overflow_seen = tx_overflow_seen;

        if (request.clear_rx) begin
            next_rd_ptr = '0;
            next_wr_ptr = '0;
            next_fifo_count = '0;
        end else begin
            unique case ({push_accepted, pop_accepted})
                2'b01: begin
                    next_rd_ptr = rd_ptr + 1'b1;
                    next_fifo_count = fifo_count - 1'b1;
                end
                2'b10: begin
                    next_fifo[wr_ptr] = rx_data;
                    next_wr_ptr = wr_ptr + 1'b1;
                    next_fifo_count = fifo_count + 1'b1;
                end
                2'b11: begin
                    next_fifo[wr_ptr] = rx_data;
                    next_rd_ptr = rd_ptr + 1'b1;
                    next_wr_ptr = wr_ptr + 1'b1;
                end
                default: begin
                end
            endcase
        end

        if (request.clear_errors) begin
            next_rx_overflow_seen = 1'b0;
            next_rx_frame_error_seen = 1'b0;
            next_tx_overflow_seen = 1'b0;
        end else begin
            if (push_requested && !push_accepted) next_rx_overflow_seen = 1'b1;
            if (rx_valid && rx_frame_error) next_rx_frame_error_seen = 1'b1;
            if (request.tx_push && !tx_accepted) next_tx_overflow_seen = 1'b1;
        end
    end

    `DFF_MEM_RST(fifo, next_fifo, clk, terminal_rst, 1'b1)
    `DFF_RST(rd_ptr, next_rd_ptr, clk, terminal_rst)
    `DFF_RST(wr_ptr, next_wr_ptr, clk, terminal_rst)
    `DFF_RST(fifo_count, next_fifo_count, clk, terminal_rst)
    `DFF_RST(rx_overflow_seen, next_rx_overflow_seen, clk, terminal_rst)
    `DFF_RST(rx_frame_error_seen, next_rx_frame_error_seen, clk, terminal_rst)
    `DFF_RST(tx_overflow_seen, next_tx_overflow_seen, clk, terminal_rst)

    `FROG_ASSERT_KNOWN(uart_terminal_status_known, clk, terminal_rst, status)
    `FROG_ASSERT(uart_terminal_count_range, clk, terminal_rst,
                 fifo_count <= rv_pkg::UART_TERMINAL_FIFO_DEPTH)
    `FROG_ASSERT(uart_terminal_full_status_matches_count, clk, terminal_rst,
                 status.rx_full ==
                 (fifo_count == rv_pkg::UART_TERMINAL_FIFO_DEPTH))

endmodule
