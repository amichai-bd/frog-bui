`include "../common/macros.svh"

// Implements the standalone UART demo register bank behind uart_ctrl.
// It receives typed MMIO reads/writes, applies byte enables to LEDR/HEX/scratch,
// reports switches and packet-error counters, and returns typed status/data.
module uart_ctrl_cr_mmio
(
    input  logic                 clk,
    input  logic                 rst,
    input  uart_ctrl_pkg::t_uart_ctrl_mmio_req  req,
    input  logic                 req_valid,
    input  logic [9:0]           switches,
    input  logic [15:0]          crc_error_count,
    input  logic [15:0]          frame_error_count,
    output uart_ctrl_pkg::t_uart_ctrl_mmio_resp resp,
    output logic [9:0]           ledr,
    output logic [7:0]           hex0,
    output logic [7:0]           hex1,
    output logic [7:0]           hex2,
    output logic [7:0]           hex3,
    output logic [7:0]           hex4,
    output logic [7:0]           hex5
);

    parameter logic [31:0] UART_CTRL_REG_LEDR     = 32'h0000_0000;
    parameter logic [31:0] UART_CTRL_REG_HEX_LO   = 32'h0000_0004;
    parameter logic [31:0] UART_CTRL_REG_HEX_HI   = 32'h0000_0008;
    parameter logic [31:0] UART_CTRL_REG_SWITCHES = 32'h0000_000c;
    parameter logic [31:0] UART_CTRL_REG_SCRATCH  = 32'h0000_0010;
    parameter logic [31:0] UART_CTRL_REG_STATUS   = 32'h0000_0014;

    logic [31:0] scratch;
    logic [31:0] next_scratch;
    logic [9:0] next_ledr;
    logic [47:0] hex_flat;
    logic [47:0] next_hex_flat;
    uart_ctrl_pkg::t_uart_ctrl_mmio_resp next_resp;
    logic [31:0] merged_word;

    always_comb begin
        next_scratch = scratch;
        next_ledr = ledr;
        next_hex_flat = hex_flat;
        next_resp = '0;
        next_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_OK;
        merged_word = '0;
        if (req_valid) begin
            next_resp.ready = 1'b1;
            case (req.address)
                UART_CTRL_REG_LEDR: begin
                    next_resp.rd_data = {22'h0, ledr};
                    merged_word = uart_ctrl_pkg::uart_ctrl_merge_word({22'h0, ledr}, req.wr_data,
                                                       req.byte_en);
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE) next_ledr = merged_word[9:0];
                end
                UART_CTRL_REG_HEX_LO: begin
                    next_resp.rd_data = hex_flat[31:0];
                    merged_word = uart_ctrl_pkg::uart_ctrl_merge_word(hex_flat[31:0], req.wr_data,
                                                       req.byte_en);
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE) next_hex_flat[31:0] = merged_word;
                end
                UART_CTRL_REG_HEX_HI: begin
                    next_resp.rd_data = {16'h0, hex_flat[47:32]};
                    merged_word = uart_ctrl_pkg::uart_ctrl_merge_word(
                        {16'h0, hex_flat[47:32]}, req.wr_data, req.byte_en);
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE)
                        next_hex_flat[47:32] = merged_word[15:0];
                end
                UART_CTRL_REG_SWITCHES: begin
                    next_resp.rd_data = {22'h0, switches};
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE)
                        next_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_READ_ONLY_WRITE;
                end
                UART_CTRL_REG_SCRATCH: begin
                    next_resp.rd_data = scratch;
                    merged_word = uart_ctrl_pkg::uart_ctrl_merge_word(scratch, req.wr_data,
                                                       req.byte_en);
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE) next_scratch = merged_word;
                end
                UART_CTRL_REG_STATUS: begin
                    next_resp.rd_data = {frame_error_count, crc_error_count};
                    if (req.opcode == uart_ctrl_pkg::UART_CTRL_MMIO_WRITE)
                        next_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_READ_ONLY_WRITE;
                end
                default: next_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_DECODE_MISS;
            endcase
        end
    end

    assign hex0 = hex_flat[7:0];
    assign hex1 = hex_flat[15:8];
    assign hex2 = hex_flat[23:16];
    assign hex3 = hex_flat[31:24];
    assign hex4 = hex_flat[39:32];
    assign hex5 = hex_flat[47:40];

    `DFF_RST(scratch, next_scratch, clk, rst)
    `DFF_RST(ledr, next_ledr, clk, rst)
    `DFF_RST(hex_flat, next_hex_flat, clk, rst)
    `DFF_RST(resp, next_resp, clk, rst)
    `FROG_ASSERT_KNOWN(uart_cr_resp_known, clk, rst, resp)

endmodule
