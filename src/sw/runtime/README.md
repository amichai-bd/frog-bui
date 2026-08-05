# runtime

Ownership: minimal freestanding runtime support.

- `runtime.c` provides `memset` and `memcpy` without a host C library.
- `vga_text.c` and `vga_font.c` provide bounded display-memory primitives.
- `keyboard.c` and `console_input.c` provide transport-independent input
  translation and polling.
- `c_smoke.c`, `mmio_api_smoke.c`, and `platform_api_smoke.c` form the first
  selector program and its target-side platform self-checks.
- Startup and placement live at `src/sw/crt0.S` and `src/sw/frog.ld`.
