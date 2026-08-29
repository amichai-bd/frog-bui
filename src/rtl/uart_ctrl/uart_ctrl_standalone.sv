// Board-demo wrapper connecting UART serial traffic to uart_ctrl_cr_mmio.
// It receives UART packets and switches, produces UART responses and LEDR/HEX
// outputs, and intentionally rejects CPU-debug-only commands in this wrapper.
module uart_ctrl_standalone
#(
    parameter int CLKS_PER_BIT = 217
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       uart_rx,
    output logic       uart_tx,
    input  logic [9:0] switches,
    output logic [9:0] ledr,
    output logic [7:0] hex0,
    output logic [7:0] hex1,
    output logic [7:0] hex2,
    output logic [7:0] hex3,
    output logic [7:0] hex4,
    output logic [7:0] hex5
);

    uart_ctrl_pkg::t_uart_ctrl_mmio_req mmio_req;
    uart_ctrl_pkg::t_uart_ctrl_mmio_resp mmio_resp;
    uart_ctrl_pkg::t_uart_ctrl_debug_req debug_req;
    uart_ctrl_pkg::t_uart_ctrl_debug_resp debug_resp;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req application_input_req;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp application_input_resp;
    logic mmio_req_valid;
    logic debug_req_valid;
    logic application_input_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req ps2_input_req;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp ps2_input_resp;
    logic ps2_input_req_valid;
    logic [15:0] crc_error_count;
    logic [15:0] frame_error_count;

    assign debug_resp.ready = debug_req_valid;
    assign debug_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign debug_resp.data = '0;
    assign application_input_resp.ready = application_input_req_valid;
    assign application_input_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign application_input_resp.data = '0;
    assign ps2_input_resp.ready = ps2_input_req_valid;
    assign ps2_input_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign ps2_input_resp.data = '0;

    uart_ctrl #(
        .CLKS_PER_BIT    (CLKS_PER_BIT),
        .USE_DEBUG_MEMORY(1'b0)
    ) u_uart_ctrl (
        .clk                (clk),
        .rst                (rst),
        .uart_rx            (uart_rx),
        .uart_tx            (uart_tx),
        .mmio_req           (mmio_req),
        .mmio_req_valid     (mmio_req_valid),
        .mmio_resp          (mmio_resp),
        .debug_req          (debug_req),
        .debug_req_valid    (debug_req_valid),
        .debug_resp         (debug_resp),
        .application_input_req       (application_input_req),
        .application_input_req_valid (application_input_req_valid),
        .application_input_resp      (application_input_resp),
        .ps2_input_req               (ps2_input_req),
        .ps2_input_req_valid         (ps2_input_req_valid),
        .ps2_input_resp              (ps2_input_resp),
        .crc_error_count    (crc_error_count),
        .frame_error_count  (frame_error_count)
    );

    uart_ctrl_cr_mmio u_uart_ctrl_cr_mmio (
        .clk                (clk),
        .rst                (rst),
        .req                (mmio_req),
        .req_valid          (mmio_req_valid),
        .switches           (switches),
        .crc_error_count    (crc_error_count),
        .frame_error_count  (frame_error_count),
        .resp               (mmio_resp),
        .ledr               (ledr),
        .hex0               (hex0),
        .hex1               (hex1),
        .hex2               (hex2),
        .hex3               (hex3),
        .hex4               (hex4),
        .hex5               (hex5)
    );

endmodule
