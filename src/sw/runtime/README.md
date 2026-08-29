# runtime

Ownership: minimal freestanding runtime support.

- `runtime.c` provides `memset` and `memcpy` without a host C library.
- `uart.c` provides blocking and nonblocking CPU-visible packet
  application-input primitives.
- `vga_text.c` and `vga_font.c` provide bounded display-memory primitives.
- `keyboard.c`, `keyboard_input.c`, and `console_input.c` provide strict Set-2
  decoding, event-level PS2/UART arbitration and recovery, and source-free
  event-to-character projection.
- `console_io.c` provides caller-owned cursor, callback I/O, fixed formatting
  and scanning, checked parsing, and bounded line editing.
- `c_smoke.c`, `mmio_api_smoke.c`, `platform_api_smoke.c`, and
  `console_io_smoke.c` form the first selector program and its target-side
  platform self-checks.
- `mmio_basic.c`, `vga_pixel_smoke.c`, and `console_demo.c` are finite,
  signature-based demos; `fpga_demo.c` is the non-returning board-visible
  CPU-UART/VGA math game with menu/exit control, multi-digit answers, an LED
  success chase, and a continuing heartbeat.
- Startup and placement live at `src/sw/crt0.S` and `src/sw/frog.ld`.
