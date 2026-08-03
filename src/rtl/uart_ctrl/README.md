# uart_ctrl

Owns UART serial, packet, command-dispatch, control-register, and standalone
RTL. `uart_ctrl_pkg.sv` is the single source for wire encodings and typed
records; `wiki/src/rtl/MAS/MAS_uart.md` owns behavior and deferrals.

CPU halt/reset/debug-memory translation lives in
`src/rtl/rv_cpu/rv_uart_debug_ctrl.sv`.
