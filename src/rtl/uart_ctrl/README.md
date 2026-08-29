# uart_ctrl

Owns the single UART serial/packet endpoint, command dispatcher, packetized
application-input FIFO, control register, and standalone RTL.
`uart_ctrl_pkg.sv` is the single source for wire encodings and typed records;
`wiki/src/rtl/MAS/MAS_uart.md` owns behavior and deferrals. There is no raw
terminal endpoint or switch-selected UART mode.

CPU halt/reset/debug-memory translation lives in
`src/rtl/rv_cpu/rv_uart_debug_ctrl.sv`.
