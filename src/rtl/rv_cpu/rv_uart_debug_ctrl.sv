`include "../common/macros.svh"

// Translates typed uart_ctrl requests into CPU halt/reset control and single
// debug-memory transactions for rv_memory_subsystem. It waits for confirmed
// halt, issues each memory request once, maps memory completion/error into a
// typed UART response, and holds halt until a resume command arrives.
module rv_uart_debug_ctrl
    import rv_pkg::*, uart_ctrl_pkg::*;
(
    input  logic                  clk,
    input  logic                  rst,
    input  t_uart_ctrl_debug_req  uart_req,
    input  logic                  uart_req_valid,
    output t_uart_ctrl_debug_resp uart_resp,
    output t_debug_mem_req        debug_mem_req,
    output logic                  debug_mem_req_valid,
    input  t_debug_mem_resp       debug_mem_resp,
    input  logic                  debug_halt_ack,
    output logic                  debug_halt_req,
    output logic                  debug_pc_rst
);

    t_uart_debug_state state;
    t_uart_debug_state next_state;
    t_uart_ctrl_debug_req active_req;
    t_uart_ctrl_debug_req next_active_req;
    t_uart_ctrl_debug_resp next_uart_resp;
    logic next_debug_halt_req;
    logic next_debug_pc_rst;

    function automatic logic opcode_needs_memory(input t_uart_ctrl_opcode opcode);
        return opcode == UART_CTRL_CMD_READ ||
               opcode == UART_CTRL_CMD_WRITE ||
               opcode == UART_CTRL_CMD_READ_BURST ||
               opcode == UART_CTRL_CMD_WRITE_BURST ||
               opcode == UART_CTRL_CMD_LOAD_IMAGE;
    endfunction

    always_comb begin
        next_state = state;
        next_active_req = active_req;
        next_uart_resp = uart_resp;
        next_uart_resp.ready = 1'b0;
        next_debug_halt_req = debug_halt_req;
        next_debug_pc_rst = 1'b0;

        case (state)
            UART_DEBUG_IDLE: begin
                if (uart_req_valid) begin
                    next_active_req = uart_req;
                    next_uart_resp.status = UART_CTRL_STATUS_OK;
                    next_uart_resp.data = '0;
                    case (uart_req.opcode)
                        UART_CTRL_CMD_HALT: begin
                            next_debug_halt_req = 1'b1;
                            next_state = debug_halt_ack ? UART_DEBUG_RESPOND :
                                                        UART_DEBUG_WAIT_HALT;
                        end
                        UART_CTRL_CMD_RESUME: begin
                            next_debug_halt_req = 1'b0;
                            next_state = UART_DEBUG_RESPOND;
                        end
                        UART_CTRL_CMD_RESET_PC: begin
                            if (debug_halt_ack) begin
                                next_debug_pc_rst = 1'b1;
                                next_state = UART_DEBUG_RESPOND;
                            end else begin
                                next_uart_resp.status = UART_CTRL_STATUS_HALT_REQUIRED;
                                next_state = UART_DEBUG_RESPOND;
                            end
                        end
                        UART_CTRL_CMD_READ,
                        UART_CTRL_CMD_WRITE,
                        UART_CTRL_CMD_READ_BURST,
                        UART_CTRL_CMD_WRITE_BURST,
                        UART_CTRL_CMD_LOAD_IMAGE: begin
                            if (debug_halt_ack) next_state = UART_DEBUG_ISSUE_MEMORY;
                            else begin
                                next_uart_resp.status = UART_CTRL_STATUS_HALT_REQUIRED;
                                next_state = UART_DEBUG_RESPOND;
                            end
                        end
                        default: begin
                            next_uart_resp.status = UART_CTRL_STATUS_UNKNOWN_OPCODE;
                            next_state = UART_DEBUG_RESPOND;
                        end
                    endcase
                end
            end
            UART_DEBUG_WAIT_HALT: begin
                if (debug_halt_ack) next_state = UART_DEBUG_RESPOND;
            end
            UART_DEBUG_ISSUE_MEMORY: begin
                next_state = UART_DEBUG_WAIT_MEMORY;
            end
            UART_DEBUG_WAIT_MEMORY: begin
                if (debug_mem_resp.status != DEBUG_MEM_STATUS_IDLE) begin
                    next_uart_resp.data = debug_mem_resp.rd_data;
                    next_uart_resp.status = debug_mem_resp.status == DEBUG_MEM_STATUS_DONE ?
                                            UART_CTRL_STATUS_OK :
                                            UART_CTRL_STATUS_MEMORY_ERROR;
                    next_state = UART_DEBUG_RESPOND;
                end
            end
            UART_DEBUG_RESPOND: begin
                next_uart_resp.ready = 1'b1;
                next_state = UART_DEBUG_IDLE;
            end
            default: next_state = UART_DEBUG_IDLE;
        endcase
    end

    assign debug_mem_req.cmd = !debug_mem_req_valid ? MEM_CMD_NONE :
                               (active_req.opcode == UART_CTRL_CMD_WRITE ||
                                active_req.opcode == UART_CTRL_CMD_WRITE_BURST ||
                                active_req.opcode == UART_CTRL_CMD_LOAD_IMAGE) ?
                                   MEM_CMD_WRITE : MEM_CMD_READ;
    assign debug_mem_req.address = active_req.address;
    assign debug_mem_req.wr_data = active_req.data;
    assign debug_mem_req.byte_en = active_req.byte_en;
    assign debug_mem_req_valid = state == UART_DEBUG_ISSUE_MEMORY &&
                                 opcode_needs_memory(active_req.opcode);

    `DFF_RST_VAL(state, next_state, clk, rst, UART_DEBUG_IDLE)
    `DFF_RST(active_req, next_active_req, clk, rst)
    `DFF_RST(uart_resp, next_uart_resp, clk, rst)
    `DFF_RST(debug_halt_req, next_debug_halt_req, clk, rst)
    `DFF_RST(debug_pc_rst, next_debug_pc_rst, clk, rst)

    `FROG_ASSERT_NEVER(debug_ctrl_no_memory_without_halt, clk, rst,
                       debug_mem_req_valid && !debug_halt_ack)
    `FROG_ASSERT_NEVER(debug_ctrl_no_pc_reset_without_halt, clk, rst,
                       debug_pc_rst && !debug_halt_ack)
    `FROG_ASSERT_STABLE_WHEN(debug_ctrl_request_stable, clk, rst,
                             debug_mem_req_valid,
                             debug_mem_req)
    `FROG_ASSERT(debug_ctrl_memory_request_one_cycle, clk, rst,
                 debug_mem_req_valid |=> !debug_mem_req_valid)

endmodule
