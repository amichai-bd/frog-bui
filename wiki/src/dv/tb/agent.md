# CPU Testbench Agent

`rv_cpu_agent` groups `rv_cpu_bfm`, `rv_cpu_driver`, and `rv_cpu_monitor` around
one virtual `rv_cpu_tb_if`. `rv_cpu_tb_config.active_agent` selects active mode,
which constructs a driver, or passive mode, which retains only observation.

The agent performs no architectural checking and does not decide test pass or
fail; those responsibilities belong to the tracker, model, and scoreboard.
