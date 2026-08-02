# CPU Testbench Environment

`rv_cpu_env` is the composition and end-of-test boundary implemented in
`src/dv/rv_cpu/tb/rv_cpu_tb_pkg.sv`. It owns the agent, retirement tracker,
reference-model hook, scoreboard, mailboxes, timeout, and final pass/fail report.
`rv_cpu_tb_config` explicitly selects active/passive agent mode and the program
path; the level0 smoke requires active mode.

The environment starts all passive consumers before the driver starts the CPU.
It passes only after the expected commit stream completes, drain cycles contain
no unexpected instruction, the load-use check was observed, and every checker
reports zero errors.
