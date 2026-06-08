# UART Controller Package Reference Hint

Purpose: capture the mature FROG UART debug protocol package shape for issues #22 and #23.

The package below is a reference contract for packet fields, command/response enums, status values, and packed request/response structs. Keep the implementation issue-driven and aligned with the UART CLI/spec files.

```systemverilog
// File: src/rtl/uart_ctrl/uart_ctrl_pkg.sv
// Project: FROG UART control IP
// Maintainer: FROG maintainers
// Header Added: 2026-05-05
// Description: UART control, packet, and standalone wrapper RTL.
// Responsibilities: Own UART transmit/receive, packet framing, and control/status integration.
// Spec: wiki/src/rtl/uart_ctrl/HAS_uart_ctrl.md; wiki/src/rtl/uart_ctrl/MAS_uart_ctrl.md; wiki/src/rtl/uart_ctrl/SPEC_uart_ctrl.md

package uart_ctrl_pkg;

    localparam logic [7:0] UART_CTRL_REQ_SOF  = 8'ha5;
    localparam logic [7:0] UART_CTRL_RESP_SOF = 8'h5a;
    localparam logic [7:0] UART_CTRL_VERSION  = 8'h01;

    localparam logic [7:0] UART_CTRL_OPCODE_READ  = 8'h00;
    localparam logic [7:0] UART_CTRL_OPCODE_WRITE = 8'h01;
    localparam logic [7:0] UART_CTRL_OPCODE_READ_BURST = 8'h02;
    localparam logic [7:0] UART_CTRL_OPCODE_WRITE_BURST = 8'h03;
    localparam logic [7:0] UART_CTRL_OPCODE_PING  = 8'h7f;

    localparam logic [7:0] UART_CTRL_STATUS_OK                  = 8'h00;
    localparam logic [7:0] UART_CTRL_STATUS_MALFORMED           = 8'h01;
    localparam logic [7:0] UART_CTRL_STATUS_UNSUPPORTED_VERSION = 8'h02;
    localparam logic [7:0] UART_CTRL_STATUS_UNKNOWN_OPCODE      = 8'h03;
    localparam logic [7:0] UART_CTRL_STATUS_MISALIGNED_ADDR     = 8'h04;
    localparam logic [7:0] UART_CTRL_STATUS_DECODE_MISS         = 8'h05;
    localparam logic [7:0] UART_CTRL_STATUS_READ_ONLY_WRITE     = 8'h06;
    localparam logic [7:0] UART_CTRL_STATUS_ILLEGAL_BYTE_EN     = 8'h07;

    localparam logic [31:0] UART_CTRL_REG_LEDR     = 32'h0000_0000;
    localparam logic [31:0] UART_CTRL_REG_HEX_LO   = 32'h0000_0004;
    localparam logic [31:0] UART_CTRL_REG_HEX_HI   = 32'h0000_0008;
    localparam logic [31:0] UART_CTRL_REG_SWITCHES = 32'h0000_000c;
    localparam logic [31:0] UART_CTRL_REG_SCRATCH  = 32'h0000_0010;
    localparam logic [31:0] UART_CTRL_REG_STATUS   = 32'h0000_0014;

    localparam logic [15:0] UART_CTRL_CRC16_INIT = 16'hffff;
    localparam logic [15:0] UART_CTRL_CRC16_POLY = 16'h1021;

    typedef enum logic [1:0] {
        UART_CTRL_IDLE,
        UART_CTRL_MMIO,
        UART_CTRL_BURST_MMIO
    } t_uart_ctrl_state;

    typedef enum logic [1:0] {
        UART_CTRL_RX_IDLE,
        UART_CTRL_RX_START,
        UART_CTRL_RX_DATA,
        UART_CTRL_RX_STOP
    } t_uart_ctrl_rx_state;

    typedef enum logic [1:0] {
        UART_CTRL_TX_IDLE,
        UART_CTRL_TX_START,
        UART_CTRL_TX_DATA,
        UART_CTRL_TX_STOP
    } t_uart_ctrl_tx_state;

    typedef enum logic [1:0] {
        UART_CTRL_PKT_RX_IDLE,
        UART_CTRL_PKT_RX_COLLECT,
        UART_CTRL_PKT_RX_WRITE_BURST
    } t_uart_ctrl_pkt_rx_state;

    typedef enum logic {
        UART_CTRL_PKT_TX_IDLE,
        UART_CTRL_PKT_TX_SEND
    } t_uart_ctrl_pkt_tx_state;

    typedef struct packed {
        logic [7:0]  opcode;
        logic [7:0]  seq;
        logic [31:0] address;
        logic [31:0] data;
        logic [3:0]  byte_en;
        logic [7:0]  status;
        logic        burst_last;
    } t_uart_ctrl_cmd;

    typedef enum logic {
        UART_CTRL_MMIO_READ,
        UART_CTRL_MMIO_WRITE
    } t_uart_ctrl_mmio_opcode;

    typedef struct packed {
        t_uart_ctrl_mmio_opcode opcode;
        logic [31:0]            address;
        logic [31:0]            wdata;
        logic [3:0]             byte_en;
    } t_uart_ctrl_mmio_req;

    typedef struct packed {
        logic        ready;
        logic [7:0]  status;
        logic [31:0] rdata;
    } t_uart_ctrl_mmio_resp;

endpackage
```
