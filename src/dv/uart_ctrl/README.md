# uart_ctrl

Owns UART/debug component and integration verification. The level0
`uart-debug-smoke` selector uses a passive transaction monitor and a
field-by-field checker for normal, burst, and error packet paths.

Run `python tools/build/frog_builder.py -uart_debug_smoke`; use `-dry_run` on a
host without ModelSim/Questa.

A real run writes its transcript to
`workdir/uart-debug-smoke/uart-debug-smoke.log`. A regression run also writes
`workdir/regression/<level>/uart-debug-smoke.log` and the level report.
