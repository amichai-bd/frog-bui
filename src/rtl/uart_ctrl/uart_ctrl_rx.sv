`include "../common/macros.svh"

// Receives an asynchronous 8-N-1 UART stream for uart_ctrl_packet_rx.
// It synchronizes uart_rx, validates the start bit at mid-bit, samples eight
// LSB-first data bits, checks the stop bit, and emits one byte-valid/error pulse.
module uart_ctrl_rx
    import uart_ctrl_pkg::*;
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       uart_rx,

    output logic       rx_valid,
    output logic [7:0] rx_data,
    output logic       rx_frame_error
);

    localparam int CLOCK_COUNT_W = $clog2(CLKS_PER_BIT + 1);
    localparam int START_SAMPLE_COUNT = (CLKS_PER_BIT / 2) - 1;
    t_uart_ctrl_rx_state state;
    t_uart_ctrl_rx_state next_state;
    logic [CLOCK_COUNT_W-1:0] clock_count;
    logic [CLOCK_COUNT_W-1:0] next_clock_count;
    logic [2:0] bit_count;
    logic [2:0] next_bit_count;
    logic [7:0] data_shift;
    logic [7:0] next_data_shift;
    logic next_rx_valid;
    logic next_rx_frame_error;
    logic uart_rx_meta;
    logic uart_rx_sync;

    always_comb begin
        next_state = state;
        next_clock_count = clock_count;
        next_bit_count = bit_count;
        next_data_shift = data_shift;
        next_rx_valid = 1'b0;
        next_rx_frame_error = 1'b0;

        case (state)
            UART_CTRL_RX_IDLE: begin
                next_clock_count = '0;
                next_bit_count = '0;
                if (!uart_rx_sync) next_state = UART_CTRL_RX_START;
            end
            UART_CTRL_RX_START: begin
                if (clock_count == START_SAMPLE_COUNT) begin
                    next_clock_count = '0;
                    next_state = uart_rx_sync ? UART_CTRL_RX_IDLE : UART_CTRL_RX_DATA;
                end else begin
                    next_clock_count = clock_count + 1'b1;
                end
            end
            UART_CTRL_RX_DATA: begin
                if (clock_count == CLKS_PER_BIT - 1) begin
                    next_clock_count = '0;
                    next_data_shift[bit_count] = uart_rx_sync;
                    if (bit_count == 3'd7) next_state = UART_CTRL_RX_STOP;
                    else next_bit_count = bit_count + 1'b1;
                end else begin
                    next_clock_count = clock_count + 1'b1;
                end
            end
            UART_CTRL_RX_STOP: begin
                if (clock_count == CLKS_PER_BIT - 1) begin
                    next_clock_count = '0;
                    next_rx_valid = 1'b1;
                    next_rx_frame_error = !uart_rx_sync;
                    next_state = UART_CTRL_RX_IDLE;
                end else begin
                    next_clock_count = clock_count + 1'b1;
                end
            end
            default: next_state = UART_CTRL_RX_IDLE;
        endcase
    end

    assign rx_data = data_shift;
    `DFF_RST_VAL(state, next_state, clk, rst, UART_CTRL_RX_IDLE)
    `DFF_RST(clock_count, next_clock_count, clk, rst)
    `DFF_RST(bit_count, next_bit_count, clk, rst)
    `DFF_RST(data_shift, next_data_shift, clk, rst)
    `DFF_RST(rx_valid, next_rx_valid, clk, rst)
    `DFF_RST(rx_frame_error, next_rx_frame_error, clk, rst)
    `DFF_RST_VAL(uart_rx_meta, uart_rx, clk, rst, 1'b1)
    `DFF_RST_VAL(uart_rx_sync, uart_rx_meta, clk, rst, 1'b1)

    `FROG_ASSERT_KNOWN(uart_rx_valid_known, clk, rst, rx_valid)
    `FROG_ASSERT(uart_rx_count_range, clk, rst, clock_count < CLKS_PER_BIT)
    `FROG_ASSERT_KNOWN(uart_rx_sync_known, clk, rst, uart_rx_sync)

endmodule
