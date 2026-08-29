// PS/2 keyboard event FIFO
//----------------------------------------------------------
// 1. Receive complete PS/2 frames from ps2_keyboard_rx.
// 2. Preserve scan-code order and per-entry error flags in an eight-entry FIFO.
// 3. Publish FIFO state and sticky diagnostics to the MMIO bridge.
//----------------------------------------------------------

`include "../common/macros.svh"

module ps2_keyboard
(
    input  logic              clk,
    input  logic              rst,
    input  logic              enable,
    input  logic              ps2_clk,
    input  logic              ps2_data,
    input  logic              pop_entry,
    input  rv_pkg::t_mmio_ps2_pulses  control_pulses,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_req inject_req,
    input  logic              inject_req_valid,

    output rv_pkg::t_mmio_ps2_status  status,
    output uart_ctrl_pkg::t_uart_ctrl_application_input_resp inject_resp,
    output rv_pkg::t_ps2_fifo_entry   debug_rx_entry,
    output logic              debug_rx_valid,
    output logic [3:0]        debug_rx_bit_count
);

    localparam int FIFO_PTR_W = $clog2(rv_pkg::PS2_FIFO_DEPTH);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    rv_pkg::t_ps2_fifo_entry fifo_mem [0:rv_pkg::PS2_FIFO_DEPTH-1];
    rv_pkg::t_ps2_fifo_entry next_fifo_mem [0:rv_pkg::PS2_FIFO_DEPTH-1];
    logic [FIFO_PTR_W-1:0] read_ptr;
    logic [FIFO_PTR_W-1:0] next_read_ptr;
    logic [FIFO_PTR_W-1:0] write_ptr;
    logic [FIFO_PTR_W-1:0] next_write_ptr;
    logic [3:0] fifo_count;
    logic [3:0] next_fifo_count;
    logic overflow_seen;
    logic next_overflow_seen;
    logic parity_error_seen;
    logic next_parity_error_seen;
    logic frame_error_seen;
    logic next_frame_error_seen;

    logic [7:0] rx_scan_code;
    logic       rx_scan_code_valid;
    logic       rx_parity_error;
    logic       rx_frame_error;
    logic [3:0] rx_bit_count;
    logic       pop_accepted;
    logic       push_requested;
    logic       push_accepted;
    logic       overflow_event;
    logic       inject_byte_en_legal;
    logic [2:0] inject_byte_count;
    logic       inject_accepted;
    logic [4:0] count_after_pop;

    assign pop_accepted = pop_entry && (fifo_count != 4'd0);
    // The receiver already qualifies frame assembly with enable. Preserve a
    // completed event even when software disables reception on that boundary.
    assign push_requested = rx_scan_code_valid;
    assign count_after_pop = {1'b0, fifo_count} - (pop_accepted ? 5'd1 : 5'd0);
    assign push_accepted = push_requested && !control_pulses.clear_fifo &&
                           (count_after_pop < rv_pkg::PS2_FIFO_DEPTH);
    assign inject_byte_en_legal =
        uart_ctrl_pkg::uart_ctrl_application_input_byte_en_legal(
            inject_req.byte_en
        );
    always_comb begin
        unique case (inject_req.byte_en)
            4'b0001: inject_byte_count = 3'd1;
            4'b0011: inject_byte_count = 3'd2;
            4'b0111: inject_byte_count = 3'd3;
            4'b1111: inject_byte_count = 3'd4;
            default: inject_byte_count = 3'd0;
        endcase
    end
    assign inject_accepted = inject_req_valid && inject_byte_en_legal &&
        enable && !control_pulses.clear_fifo &&
        (count_after_pop + (push_accepted ? 5'd1 : 5'd0) +
         inject_byte_count <= rv_pkg::PS2_FIFO_DEPTH);
    assign inject_resp.ready = inject_req_valid;
    assign inject_resp.status = !inject_byte_en_legal ?
        uart_ctrl_pkg::UART_CTRL_STATUS_ILLEGAL_BYTE_EN :
        inject_accepted ? uart_ctrl_pkg::UART_CTRL_STATUS_OK :
                          uart_ctrl_pkg::UART_CTRL_STATUS_BUSY;
    assign inject_resp.data = {27'b0, count_after_pop} +
        (push_accepted ? 32'd1 : 32'd0) +
        (inject_accepted ? inject_byte_count : 3'd0);

    //----------------------------------------------------------
    // Receiver
    //----------------------------------------------------------

    ps2_keyboard_rx u_ps2_keyboard_rx (
        .clk              (clk),
        .rst              (rst),
        .enable           (enable),
        .ps2_clk          (ps2_clk),
        .ps2_data         (ps2_data),
        .scan_code        (rx_scan_code),
        .scan_code_valid  (rx_scan_code_valid),
        .parity_error     (rx_parity_error),
        .frame_error      (rx_frame_error),
        .bit_count        (rx_bit_count)
    );

    //----------------------------------------------------------
    // FIFO next state
    //----------------------------------------------------------

    always_comb begin
        for (int index = 0; index < rv_pkg::PS2_FIFO_DEPTH; index++) begin
            next_fifo_mem[index] = fifo_mem[index];
        end
        next_read_ptr = read_ptr;
        next_write_ptr = write_ptr;
        next_fifo_count = fifo_count;
        overflow_event = 1'b0;

        if (control_pulses.clear_fifo) begin
            for (int index = 0; index < rv_pkg::PS2_FIFO_DEPTH; index++) begin
                next_fifo_mem[index] = '0;
            end
            next_read_ptr = '0;
            next_write_ptr = '0;
            next_fifo_count = '0;
        end else begin
            if (pop_accepted) begin
                next_read_ptr = (read_ptr == rv_pkg::PS2_FIFO_DEPTH - 1) ?
                                '0 : read_ptr + 1'b1;
                next_fifo_count = fifo_count - 1'b1;
            end

            if (push_accepted) begin
                next_fifo_mem[write_ptr] = '{
                    frame_error:  rx_frame_error,
                    parity_error: rx_parity_error,
                    scan_code:    rx_scan_code
                };
            end
            if (inject_accepted) begin
                for (int lane = 0;
                     lane < uart_ctrl_pkg::UART_CTRL_BYTE_EN_W;
                     lane++) begin
                    if (inject_req.byte_en[lane]) begin
                        next_fifo_mem[FIFO_PTR_W'(
                            write_ptr + lane + (push_accepted ? 1 : 0)
                        )] = '{
                            frame_error:  1'b0,
                            parity_error: 1'b0,
                            scan_code:    inject_req.data[lane * 8 +: 8]
                        };
                    end
                end
            end
            next_write_ptr = write_ptr + FIFO_PTR_W'(push_accepted) +
                             FIFO_PTR_W'(inject_accepted ? inject_byte_count : 3'd0);
            next_fifo_count = count_after_pop + (push_accepted ? 5'd1 : 5'd0) +
                              (inject_accepted ? inject_byte_count : 3'd0);
            if ((push_requested && !push_accepted) ||
                (inject_req_valid && inject_byte_en_legal && enable &&
                 !inject_accepted)) begin
                overflow_event = 1'b1;
            end
        end

        next_overflow_seen = control_pulses.clear_errors ?
                             1'b0 : overflow_seen;
        next_parity_error_seen = control_pulses.clear_errors ?
                                 1'b0 : parity_error_seen;
        next_frame_error_seen = control_pulses.clear_errors ?
                                1'b0 : frame_error_seen;

        if (overflow_event) begin
            next_overflow_seen = 1'b1;
        end
        if (rx_parity_error) begin
            next_parity_error_seen = 1'b1;
        end
        if (rx_frame_error) begin
            next_frame_error_seen = 1'b1;
        end
    end

    //----------------------------------------------------------
    // Status and debug outputs
    //----------------------------------------------------------

    assign status.rd_entry = (fifo_count == 4'd0) ? '0 : fifo_mem[read_ptr];
    assign status.rd_valid = fifo_count != 4'd0;
    assign status.fifo_empty = fifo_count == 4'd0;
    assign status.fifo_full = fifo_count == rv_pkg::PS2_FIFO_DEPTH;
    assign status.fifo_count = fifo_count;
    assign status.overflow_seen = overflow_seen;
    assign status.parity_error_seen = parity_error_seen;
    assign status.frame_error_seen = frame_error_seen;
    assign status.error_seen = overflow_seen || parity_error_seen ||
                               frame_error_seen;

    assign debug_rx_entry = '{
        frame_error:  rx_frame_error,
        parity_error: rx_parity_error,
        scan_code:    rx_scan_code
    };
    assign debug_rx_valid = rx_scan_code_valid;
    assign debug_rx_bit_count = rx_bit_count;

    //----------------------------------------------------------
    // FIFO and sticky state
    //----------------------------------------------------------

    `DFF_MEM_RST(fifo_mem, next_fifo_mem, clk, rst, 1'b1)
    `DFF_RST(read_ptr, next_read_ptr, clk, rst)
    `DFF_RST(write_ptr, next_write_ptr, clk, rst)
    `DFF_RST(fifo_count, next_fifo_count, clk, rst)
    `DFF_RST(overflow_seen, next_overflow_seen, clk, rst)
    `DFF_RST(parity_error_seen, next_parity_error_seen, clk, rst)
    `DFF_RST(frame_error_seen, next_frame_error_seen, clk, rst)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(ps2_fifo_count_range, clk, rst,
                 fifo_count <= rv_pkg::PS2_FIFO_DEPTH)
    `FROG_ASSERT(ps2_fifo_empty_consistent, clk, rst,
                 status.fifo_empty == (fifo_count == 4'd0))
    `FROG_ASSERT(ps2_fifo_full_consistent, clk, rst,
                 status.fifo_full == (fifo_count == rv_pkg::PS2_FIFO_DEPTH))
    `FROG_ASSERT_KNOWN(ps2_fifo_status_known, clk, rst, status)

endmodule
