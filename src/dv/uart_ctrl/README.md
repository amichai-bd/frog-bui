# uart_ctrl

Owns UART host/control component and integration verification. The level0
`uart-host-smoke` selector uses a passive transaction monitor and a
field-by-field checker for normal, burst, and error packet paths.

Run `python tools/build/frog_builder.py -uart_host_smoke`; use `-dry_run` on a
host without ModelSim/Questa.

A real run writes its transcript to
`workdir/uart-host-smoke/uart-host-smoke.log`. A regression run also writes
`workdir/regression/<level>/uart-host-smoke.log` and the level report.
