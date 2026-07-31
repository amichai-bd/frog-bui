# CPU Testbench Monitor

`rv_cpu_monitor` is passive. On each clock it publishes a typed observation
containing `retire_Q104H` and its commit qualifier. It may also count lower-level
events, currently the load-use hazard, for focused component checks.

Raw observations are not architectural commits. The retirement tracker owns
that qualification boundary.
