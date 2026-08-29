`include "../common/macros.svh"

// Translates typed uart_ctrl requests into CPU halt/reset control and single
// host-memory transactions for rv_memory_subsystem. Memory requests use a
// ready/valid handshake while halt/reset remain explicit host-control actions.
module rv_uart_host_ctrl
(
    input  logic                  clk,
    input  logic                  rst,
    input  uart_ctrl_pkg::t_uart_ctrl_host_req  uart_req,
    input  logic                  uart_req_valid,
    output uart_ctrl_pkg::t_uart_ctrl_host_resp uart_resp,
    output rv_pkg::t_host_mem_req        host_mem_req,
    output logic                  host_mem_req_valid,
    input  logic                  host_mem_req_ready,
    input  rv_pkg::t_host_mem_resp       host_mem_resp,
    input  logic                  debug_halt_ack,
    output logic                  debug_halt_req,
    output logic                  debug_pc_rst
);

    uart_ctrl_pkg::t_uart_host_state state;
    uart_ctrl_pkg::t_uart_host_state next_state;
    uart_ctrl_pkg::t_uart_ctrl_host_req active_req;
    uart_ctrl_pkg::t_uart_ctrl_host_req next_active_req;
    uart_ctrl_pkg::t_uart_ctrl_host_resp next_uart_resp;
    logic next_debug_halt_req;
    logic next_debug_pc_rst;

    function automatic logic opcode_needs_memory(input uart_ctrl_pkg::t_uart_ctrl_opcode opcode);
        return opcode == uart_ctrl_pkg::UART_CTRL_CMD_READ ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_READ_BURST ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE_BURST ||
               opcode == uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE;
    endfunction

    always_comb begin
        next_state = state;
        next_active_req = active_req;
        next_uart_resp = uart_resp;
        next_uart_resp.ready = 1'b0;
        next_debug_halt_req = debug_halt_req;
        next_debug_pc_rst = 1'b0;

        case (state)
            uart_ctrl_pkg::UART_HOST_IDLE: begin
                if (uart_req_valid) begin
                    next_active_req = uart_req;
                    next_uart_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_OK;
                    next_uart_resp.data = '0;
                    case (uart_req.opcode)
                        uart_ctrl_pkg::UART_CTRL_CMD_HALT: begin
                            next_debug_halt_req = 1'b1;
                            next_state = debug_halt_ack ? uart_ctrl_pkg::UART_HOST_RESPOND :
                                                        uart_ctrl_pkg::UART_HOST_WAIT_HALT;
                        end
                        uart_ctrl_pkg::UART_CTRL_CMD_RESUME: begin
                            next_debug_halt_req = 1'b0;
                            next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
                        end
                        uart_ctrl_pkg::UART_CTRL_CMD_RESET_PC: begin
                            if (debug_halt_ack) begin
                                next_debug_pc_rst = 1'b1;
                                next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
                            end else begin
                                next_uart_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_HALT_REQUIRED;
                                next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
                            end
                        end
                        uart_ctrl_pkg::UART_CTRL_CMD_READ,
                        uart_ctrl_pkg::UART_CTRL_CMD_WRITE,
                        uart_ctrl_pkg::UART_CTRL_CMD_READ_BURST,
                        uart_ctrl_pkg::UART_CTRL_CMD_WRITE_BURST,
                        uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE: begin
                            next_state = uart_ctrl_pkg::UART_HOST_ISSUE_MEMORY;
                        end
                        default: begin
                            next_uart_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
                            next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
                        end
                    endcase
                end
            end
            uart_ctrl_pkg::UART_HOST_WAIT_HALT: begin
                if (debug_halt_ack) next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
            end
            uart_ctrl_pkg::UART_HOST_ISSUE_MEMORY: begin
                if (host_mem_req_ready) next_state = uart_ctrl_pkg::UART_HOST_WAIT_MEMORY;
            end
            uart_ctrl_pkg::UART_HOST_WAIT_MEMORY: begin
                if (host_mem_resp.status != rv_pkg::HOST_MEM_STATUS_IDLE) begin
                    next_uart_resp.data = host_mem_resp.rd_data;
                    next_uart_resp.status = host_mem_resp.status == rv_pkg::HOST_MEM_STATUS_DONE ?
                                            uart_ctrl_pkg::UART_CTRL_STATUS_OK :
                                            uart_ctrl_pkg::UART_CTRL_STATUS_MEMORY_ERROR;
                    next_state = uart_ctrl_pkg::UART_HOST_RESPOND;
                end
            end
            uart_ctrl_pkg::UART_HOST_RESPOND: begin
                next_uart_resp.ready = 1'b1;
                next_state = uart_ctrl_pkg::UART_HOST_IDLE;
            end
            default: next_state = uart_ctrl_pkg::UART_HOST_IDLE;
        endcase
    end

    assign host_mem_req.cmd = !host_mem_req_valid ? rv_pkg::MEM_CMD_NONE :
                               (active_req.opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE ||
                                active_req.opcode == uart_ctrl_pkg::UART_CTRL_CMD_WRITE_BURST ||
                                active_req.opcode == uart_ctrl_pkg::UART_CTRL_CMD_LOAD_IMAGE) ?
                                   rv_pkg::MEM_CMD_WRITE : rv_pkg::MEM_CMD_READ;
    assign host_mem_req.address = active_req.address;
    assign host_mem_req.wr_data = active_req.data;
    assign host_mem_req.byte_en = active_req.byte_en;
    assign host_mem_req_valid = state == uart_ctrl_pkg::UART_HOST_ISSUE_MEMORY &&
                                 opcode_needs_memory(active_req.opcode);

    `DFF_RST_VAL(state, next_state, clk, rst, uart_ctrl_pkg::UART_HOST_IDLE)
    `DFF_RST(active_req, next_active_req, clk, rst)
    `DFF_RST(uart_resp, next_uart_resp, clk, rst)
    `DFF_RST(debug_halt_req, next_debug_halt_req, clk, rst)
    `DFF_RST(debug_pc_rst, next_debug_pc_rst, clk, rst)

    `FROG_ASSERT_NEVER(host_ctrl_no_pc_reset_without_halt, clk, rst,
                       debug_pc_rst && !debug_halt_ack)
    `FROG_ASSERT_STABLE_WHEN(host_ctrl_request_stable_while_waiting, clk, rst,
                             host_mem_req_valid && !host_mem_req_ready,
                             host_mem_req)
    `FROG_ASSERT(host_ctrl_memory_request_completes_on_accept, clk, rst,
                 (host_mem_req_valid && host_mem_req_ready) |=> !host_mem_req_valid)

endmodule
