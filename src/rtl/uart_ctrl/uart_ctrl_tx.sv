`include "../common/macros.svh"

// Transmits one byte from uart_ctrl_packet_tx as an 8-N-1 UART frame.
// It accepts data only while tx_ready, holds start/data/stop bits for
// CLKS_PER_BIT clocks, sends data LSB first, and returns TX high after reset.
module uart_ctrl_tx
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       tx_valid,
    input  logic [7:0] tx_data,

    output logic       tx_ready,
    output logic       uart_tx
);

    localparam int CLOCK_COUNT_W = $clog2(CLKS_PER_BIT + 1);
    uart_ctrl_pkg::t_uart_ctrl_tx_state state;
    uart_ctrl_pkg::t_uart_ctrl_tx_state next_state;
    logic [CLOCK_COUNT_W-1:0] clock_count;
    logic [CLOCK_COUNT_W-1:0] next_clock_count;
    logic [2:0] bit_count;
    logic [2:0] next_bit_count;
    logic [7:0] data_shift;
    logic [7:0] next_data_shift;

    always_comb begin
        next_state = state;
        next_clock_count = clock_count;
        next_bit_count = bit_count;
        next_data_shift = data_shift;
        case (state)
            uart_ctrl_pkg::UART_CTRL_TX_IDLE: begin
                next_clock_count = '0;
                next_bit_count = '0;
                if (tx_valid) begin
                    next_data_shift = tx_data;
                    next_state = uart_ctrl_pkg::UART_CTRL_TX_START;
                end
            end
            uart_ctrl_pkg::UART_CTRL_TX_START: begin
                if (clock_count == CLKS_PER_BIT - 1) begin
                    next_clock_count = '0;
                    next_state = uart_ctrl_pkg::UART_CTRL_TX_DATA;
                end else next_clock_count = clock_count + 1'b1;
            end
            uart_ctrl_pkg::UART_CTRL_TX_DATA: begin
                if (clock_count == CLKS_PER_BIT - 1) begin
                    next_clock_count = '0;
                    if (bit_count == 3'd7) next_state = uart_ctrl_pkg::UART_CTRL_TX_STOP;
                    else next_bit_count = bit_count + 1'b1;
                end else next_clock_count = clock_count + 1'b1;
            end
            uart_ctrl_pkg::UART_CTRL_TX_STOP: begin
                if (clock_count == CLKS_PER_BIT - 1) begin
                    next_clock_count = '0;
                    next_state = uart_ctrl_pkg::UART_CTRL_TX_IDLE;
                end else next_clock_count = clock_count + 1'b1;
            end
            default: next_state = uart_ctrl_pkg::UART_CTRL_TX_IDLE;
        endcase
    end

    assign tx_ready = state == uart_ctrl_pkg::UART_CTRL_TX_IDLE;
    assign uart_tx = state == uart_ctrl_pkg::UART_CTRL_TX_START ? 1'b0 :
                     state == uart_ctrl_pkg::UART_CTRL_TX_DATA  ? data_shift[bit_count] : 1'b1;

    `DFF_RST_VAL(state, next_state, clk, rst, uart_ctrl_pkg::UART_CTRL_TX_IDLE)
    `DFF_RST(clock_count, next_clock_count, clk, rst)
    `DFF_RST(bit_count, next_bit_count, clk, rst)
    `DFF_RST(data_shift, next_data_shift, clk, rst)

    `FROG_ASSERT_KNOWN(uart_tx_ready_known, clk, rst, tx_ready)
    `FROG_ASSERT(uart_tx_count_range, clk, rst, clock_count < CLKS_PER_BIT)

endmodule
