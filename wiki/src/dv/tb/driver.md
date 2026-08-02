# CPU Testbench Driver

`rv_cpu_driver` translates a smoke-test request into ordered BFM operations:
initialize, load the selected program, then start the CPU. It never directly
drives interface fields and does not sample DUT results.

Reusable sequences remain a future extension; the current single request keeps
the issue #16 environment lightweight.
