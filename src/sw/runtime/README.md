# runtime

Ownership: minimal freestanding runtime support.

- `runtime.c` provides `memset` and `memcpy` without a host C library.
- `c_smoke.c` is the first selector program.
- Startup and placement live at `src/sw/crt0.S` and `src/sw/frog.ld`.
