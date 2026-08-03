# uart_ctrl

Owns UART/debug component and integration verification. The level0
`uart-debug-smoke` selector uses a passive transaction monitor and a
field-by-field checker for normal, burst, and error packet paths.

Run `python tools/build/frog_builder.py -uart_debug_smoke`; use `-dry_run` on a
host without ModelSim/Questa.
