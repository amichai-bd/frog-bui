`include "../common/macros.svh"

// CPU-visible application-input FIFO fed only by validated uart_ctrl packets.
// A host request enqueues one to four low-order data bytes atomically. The CPU
// may pop bytes while running; a full FIFO rejects the complete host request.
module uart_application_input
(
    input  logic clk,
    input  logic rst,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_req host_req,
    input  logic host_req_valid,
    output uart_ctrl_pkg::t_uart_ctrl_application_input_resp host_resp,
    input  rv_pkg::t_uart_application_input_req cpu_req,
    output rv_pkg::t_uart_application_input_status cpu_status
);

    localparam int FIFO_PTR_W = $clog2(rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH);

    logic [7:0] fifo [0:rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH-1];
    logic [7:0] next_fifo [0:rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH-1];
    logic [FIFO_PTR_W-1:0] rd_ptr;
    logic [FIFO_PTR_W-1:0] next_rd_ptr;
    logic [FIFO_PTR_W-1:0] wr_ptr;
    logic [FIFO_PTR_W-1:0] next_wr_ptr;
    logic [rv_pkg::UART_APPLICATION_INPUT_COUNT_W-1:0] fifo_count;
    logic [rv_pkg::UART_APPLICATION_INPUT_COUNT_W-1:0] next_fifo_count;
    logic overflow_seen;
    logic next_overflow_seen;
    logic pop_accepted;
    logic host_byte_en_legal;
    logic [2:0] host_byte_count;
    logic host_accepted;

    assign pop_accepted = cpu_req.pop && (fifo_count != '0) && !cpu_req.clear;
    assign host_byte_en_legal =
        uart_ctrl_pkg::uart_ctrl_application_input_byte_en_legal(host_req.byte_en);

    always_comb begin
        unique case (host_req.byte_en)
            4'b0001: host_byte_count = 3'd1;
            4'b0011: host_byte_count = 3'd2;
            4'b0111: host_byte_count = 3'd3;
            4'b1111: host_byte_count = 3'd4;
            default: host_byte_count = 3'd0;
        endcase
    end

    assign host_accepted = host_req_valid && host_byte_en_legal &&
        ((cpu_req.clear ? '0 : fifo_count) -
         (pop_accepted ? 1'b1 : 1'b0) + host_byte_count <=
         rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH);

    assign cpu_status.data = (fifo_count != '0) ? fifo[rd_ptr] : '0;
    assign cpu_status.ready = fifo_count != '0;
    assign cpu_status.full = fifo_count == rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH;
    assign cpu_status.count = fifo_count;
    assign cpu_status.overflow_seen = overflow_seen;

    assign host_resp.ready = host_req_valid;
    assign host_resp.status = !host_byte_en_legal ?
        uart_ctrl_pkg::UART_CTRL_STATUS_ILLEGAL_BYTE_EN :
        host_accepted ? uart_ctrl_pkg::UART_CTRL_STATUS_OK :
                        uart_ctrl_pkg::UART_CTRL_STATUS_BUSY;
    assign host_resp.data = {{(uart_ctrl_pkg::UART_CTRL_DATA_W -
                               rv_pkg::UART_APPLICATION_INPUT_COUNT_W){1'b0}},
                             next_fifo_count};

    always_comb begin
        next_fifo = fifo;
        next_rd_ptr = rd_ptr;
        next_wr_ptr = wr_ptr;
        next_fifo_count = fifo_count;
        next_overflow_seen = overflow_seen;

        if (cpu_req.clear) begin
            next_rd_ptr = '0;
            next_wr_ptr = '0;
            next_fifo_count = '0;
        end else if (pop_accepted) begin
            next_rd_ptr = rd_ptr + 1'b1;
            next_fifo_count = fifo_count - 1'b1;
        end

        if (host_accepted) begin
            for (int lane = 0; lane < uart_ctrl_pkg::UART_CTRL_BYTE_EN_W; lane++) begin
                if (host_req.byte_en[lane]) begin
                    next_fifo[next_wr_ptr + FIFO_PTR_W'(lane)] =
                        host_req.data[lane * 8 +: 8];
                end
            end
            next_wr_ptr = next_wr_ptr + FIFO_PTR_W'(host_byte_count);
            next_fifo_count = next_fifo_count + host_byte_count;
        end

        if (cpu_req.clear_errors) begin
            next_overflow_seen = 1'b0;
        end
        if (host_req_valid && host_byte_en_legal && !host_accepted) begin
            next_overflow_seen = 1'b1;
        end
    end

    `DFF_MEM_RST(fifo, next_fifo, clk, rst, 1'b1)
    `DFF_RST(rd_ptr, next_rd_ptr, clk, rst)
    `DFF_RST(wr_ptr, next_wr_ptr, clk, rst)
    `DFF_RST(fifo_count, next_fifo_count, clk, rst)
    `DFF_RST(overflow_seen, next_overflow_seen, clk, rst)

    `FROG_ASSERT_KNOWN(uart_application_input_status_known, clk, rst, cpu_status)
    `FROG_ASSERT(uart_application_input_count_range, clk, rst,
                 fifo_count <= rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH)
    `FROG_ASSERT(uart_application_input_full_matches_count, clk, rst,
                 cpu_status.full ==
                 (fifo_count == rv_pkg::UART_APPLICATION_INPUT_FIFO_DEPTH))

endmodule
