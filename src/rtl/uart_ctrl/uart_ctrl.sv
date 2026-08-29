`include "../common/macros.svh"

// Top-level UART packet engine connecting serial RX/TX to one MMIO or CPU
// debug request at a time. It validates decoded commands, holds requests until
// their typed response arrives, sequences burst reads, and returns one packet
// per result through uart_ctrl_packet_tx.
module uart_ctrl
#(
    parameter int CLKS_PER_BIT = 217,
    parameter int PACKET_TIMEOUT_CLKS = CLKS_PER_BIT * 384,
    parameter logic [31:0] IMPLEMENTATION_ID = 32'h5543_5452,
    parameter bit USE_DEBUG_MEMORY = 1'b1
) (
    input  logic                  clk,
    input  logic                  rst,
    input  logic                  uart_rx,
    output logic                  uart_tx,

    output uart_ctrl_pkg::t_uart_ctrl_mmio_req   mmio_req,
    output logic                  mmio_req_valid,
    input  uart_ctrl_pkg::t_uart_ctrl_mmio_resp  mmio_resp,

    output uart_ctrl_pkg::t_uart_ctrl_debug_req  debug_req,
    output logic                  debug_req_valid,
    input  uart_ctrl_pkg::t_uart_ctrl_debug_resp debug_resp,

    output uart_ctrl_pkg::t_uart_ctrl_application_input_req application_input_req,
    output logic                  application_input_req_valid,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_resp application_input_resp,

    output uart_ctrl_pkg::t_uart_ctrl_application_input_req ps2_input_req,
    output logic                  ps2_input_req_valid,
    input  uart_ctrl_pkg::t_uart_ctrl_application_input_resp ps2_input_resp,

    output logic [15:0]           crc_error_count,
    output logic [15:0]           frame_error_count
);

    logic rx_valid;
    logic [7:0] rx_data;
    logic rx_frame_error;
    logic cmd_valid;
    uart_ctrl_pkg::t_uart_ctrl_cmd cmd;
    uart_ctrl_pkg::t_uart_ctrl_cmd active_cmd;
    uart_ctrl_pkg::t_uart_ctrl_cmd next_active_cmd;
    uart_ctrl_pkg::t_uart_ctrl_state state;
    uart_ctrl_pkg::t_uart_ctrl_state next_state;
    uart_ctrl_pkg::t_uart_ctrl_status response_status;
    uart_ctrl_pkg::t_uart_ctrl_status next_response_status;
    logic [31:0] response_data;
    logic [31:0] next_response_data;
    logic packet_tx_busy;
    logic packet_tx_start;
    uart_ctrl_pkg::t_uart_ctrl_resp packet_resp;

    function automatic logic opcode_is_debug(input uart_ctrl_pkg::t_uart_ctrl_opcode opcode);
        return opcode == uart_ctrl_pkg::UART_CTRL_CMD_HALT ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_RESET_PC ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_RESUME ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE;
    endfunction

    function automatic logic opcode_is_memory(input uart_ctrl_pkg::t_uart_ctrl_opcode opcode);
        return opcode == uart_ctrl_pkg::UART_CTRL_CMD_READ ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_READ_BURST ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE_BURST ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE;
    endfunction

    always_comb begin
        next_state = state;
        next_active_cmd = active_cmd;
        next_response_status = response_status;
        next_response_data = response_data;
        packet_tx_start = 1'b0;

        case (state)
            uart_ctrl_pkg::UART_CTRL_IDLE: begin
                if (cmd_valid) begin
                    next_active_cmd = cmd;
                    next_response_status = cmd.status;
                    next_response_data = IMPLEMENTATION_ID;
                    if (cmd.status != uart_ctrl_pkg::UART_CTRL_STATUS_OK)
                        next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                    else if (cmd.opcode == uart_ctrl_pkg::UART_CTRL_CMD_PING)
                        next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                    else if (cmd.opcode ==
                             uart_ctrl_pkg::UART_CTRL_CMD_APPLICATION_INPUT ||
                             cmd.opcode == uart_ctrl_pkg::UART_CTRL_CMD_PS2_INPUT) begin
                        if ((cmd.address != '0) || (cmd.burst_len != 8'd1)) begin
                            next_response_status = uart_ctrl_pkg::UART_CTRL_STATUS_MALFORMED;
                            next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                        end else if (!uart_ctrl_pkg::uart_ctrl_application_input_byte_en_legal(
                                         cmd.byte_en)) begin
                            next_response_status =
                                uart_ctrl_pkg::UART_CTRL_STATUS_ILLEGAL_BYTE_EN;
                            next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                        end else begin
                            next_state = cmd.opcode ==
                                uart_ctrl_pkg::UART_CTRL_CMD_PS2_INPUT ?
                                uart_ctrl_pkg::UART_CTRL_WAIT_PS2_INPUT :
                                uart_ctrl_pkg::UART_CTRL_WAIT_APPLICATION_INPUT;
                        end
                    end
                    else if (!uart_ctrl_pkg::uart_ctrl_byte_en_legal(cmd.byte_en) &&
                             opcode_is_memory(cmd.opcode)) begin
                        next_response_status = uart_ctrl_pkg::UART_CTRL_STATUS_ILLEGAL_BYTE_EN;
                        next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                    end else if ((cmd.address[1:0] != 2'b00) &&
                                 opcode_is_memory(cmd.opcode)) begin
                        next_response_status = uart_ctrl_pkg::UART_CTRL_STATUS_MISALIGNED_ADDR;
                        next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                    end else if (opcode_is_memory(cmd.opcode) &&
                                 (cmd.opcode != uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE)) begin
                        next_state = USE_DEBUG_MEMORY ? uart_ctrl_pkg::UART_CTRL_WAIT_DEBUG :
                                                       uart_ctrl_pkg::UART_CTRL_WAIT_MMIO;
                    end else if (opcode_is_debug(cmd.opcode)) begin
                        next_state = uart_ctrl_pkg::UART_CTRL_WAIT_DEBUG;
                    end else begin
                        next_response_status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
                        next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                    end
                end
            end
            uart_ctrl_pkg::UART_CTRL_WAIT_MMIO: begin
                if (mmio_resp.ready) begin
                    next_response_status = mmio_resp.status;
                    next_response_data = mmio_resp.rd_data;
                    next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                end
            end
            uart_ctrl_pkg::UART_CTRL_WAIT_DEBUG: begin
                if (debug_resp.ready) begin
                    next_response_status = debug_resp.status;
                    next_response_data = debug_resp.data;
                    next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                end
            end
            uart_ctrl_pkg::UART_CTRL_WAIT_APPLICATION_INPUT: begin
                if (application_input_resp.ready) begin
                    next_response_status = application_input_resp.status;
                    next_response_data = application_input_resp.data;
                    next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                end
            end
            uart_ctrl_pkg::UART_CTRL_WAIT_PS2_INPUT: begin
                if (ps2_input_resp.ready) begin
                    next_response_status = ps2_input_resp.status;
                    next_response_data = ps2_input_resp.data;
                    next_state = uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE;
                end
            end
            uart_ctrl_pkg::UART_CTRL_SEND_RESPONSE: begin
                if (!packet_tx_busy) begin
                    packet_tx_start = 1'b1;
                    next_state = uart_ctrl_pkg::UART_CTRL_WAIT_RESPONSE_TX;
                end
            end
            uart_ctrl_pkg::UART_CTRL_WAIT_RESPONSE_TX: begin
                if (!packet_tx_busy) begin
                    if ((active_cmd.opcode == uart_ctrl_pkg::UART_CTRL_CMD_READ_BURST) &&
                        (active_cmd.burst_len > 8'd1) &&
                        (response_status == uart_ctrl_pkg::UART_CTRL_STATUS_OK)) begin
                        next_active_cmd.address = active_cmd.address + 32'd4;
                        next_active_cmd.burst_len = active_cmd.burst_len - 1'b1;
                        next_active_cmd.burst_last = active_cmd.burst_len == 8'd2;
                        next_state = USE_DEBUG_MEMORY ? uart_ctrl_pkg::UART_CTRL_WAIT_DEBUG :
                                                       uart_ctrl_pkg::UART_CTRL_WAIT_MMIO;
                    end else begin
                        next_state = uart_ctrl_pkg::UART_CTRL_IDLE;
                    end
                end
            end
            default: next_state = uart_ctrl_pkg::UART_CTRL_IDLE;
        endcase
    end

    assign mmio_req.opcode =
        (active_cmd.opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE ||
         active_cmd.opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE_BURST) ?
            uart_ctrl_pkg::UART_CTRL_MMIO_WRITE : uart_ctrl_pkg::UART_CTRL_MMIO_READ;
    assign mmio_req.address = active_cmd.address;
    assign mmio_req.wr_data = active_cmd.data;
    assign mmio_req.byte_en = active_cmd.byte_en;
    assign mmio_req_valid = state == uart_ctrl_pkg::UART_CTRL_WAIT_MMIO;

    assign debug_req.opcode = active_cmd.opcode;
    assign debug_req.address = active_cmd.address;
    assign debug_req.data = active_cmd.data;
    assign debug_req.byte_en = active_cmd.byte_en;
    assign debug_req.burst_len = active_cmd.burst_len;
    assign debug_req_valid = state == uart_ctrl_pkg::UART_CTRL_WAIT_DEBUG;

    assign application_input_req.data = active_cmd.data;
    assign application_input_req.byte_en = active_cmd.byte_en;
    assign application_input_req_valid =
        state == uart_ctrl_pkg::UART_CTRL_WAIT_APPLICATION_INPUT;
    assign ps2_input_req.data = active_cmd.data;
    assign ps2_input_req.byte_en = active_cmd.byte_en;
    assign ps2_input_req_valid =
        state == uart_ctrl_pkg::UART_CTRL_WAIT_PS2_INPUT;

    assign packet_resp.status = response_status;
    assign packet_resp.seq = active_cmd.seq;
    assign packet_resp.address = active_cmd.address;
    assign packet_resp.data = response_data;
    assign packet_resp.byte_en = active_cmd.byte_en;
    assign packet_resp.burst_len = active_cmd.burst_len;

    uart_ctrl_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_uart_ctrl_rx (
        .clk             (clk),
        .rst             (rst),
        .uart_rx         (uart_rx),
        .rx_valid        (rx_valid),
        .rx_data         (rx_data),
        .rx_frame_error  (rx_frame_error)
    );

    uart_ctrl_packet_rx #(
        .PACKET_TIMEOUT_CLKS(PACKET_TIMEOUT_CLKS)
    ) u_uart_ctrl_packet_rx (
        .clk                (clk),
        .rst                (rst),
        .rx_valid           (rx_valid),
        .rx_data            (rx_data),
        .rx_frame_error     (rx_frame_error),
        .cmd_valid          (cmd_valid),
        .cmd                (cmd),
        .crc_error_count    (crc_error_count),
        .frame_error_count  (frame_error_count)
    );

    uart_ctrl_packet_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_uart_ctrl_packet_tx (
        .clk      (clk),
        .rst      (rst),
        .start    (packet_tx_start),
        .resp     (packet_resp),
        .busy     (packet_tx_busy),
        .uart_tx  (uart_tx)
    );

    `DFF_RST_VAL(state, next_state, clk, rst, uart_ctrl_pkg::UART_CTRL_IDLE)
    `DFF_RST(active_cmd, next_active_cmd, clk, rst)
    `DFF_RST_VAL(response_status, next_response_status, clk, rst,
                 uart_ctrl_pkg::UART_CTRL_STATUS_OK)
    `DFF_RST(response_data, next_response_data, clk, rst)

    `FROG_ASSERT_STABLE_WHEN(uart_mmio_req_stable, clk, rst,
                             mmio_req_valid && !mmio_resp.ready, mmio_req)
    `FROG_ASSERT_NEVER(uart_no_dual_request, clk, rst,
                       (mmio_req_valid && debug_req_valid) ||
                       (mmio_req_valid && application_input_req_valid) ||
                       (debug_req_valid && application_input_req_valid) ||
                       (mmio_req_valid && ps2_input_req_valid) ||
                       (debug_req_valid && ps2_input_req_valid) ||
                       (application_input_req_valid && ps2_input_req_valid))

endmodule
