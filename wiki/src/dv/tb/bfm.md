# CPU Testbench BFM

`rv_cpu_bfm` owns cycle-level access to `rv_cpu_tb_if`. Its tasks initialize
reset/debug state, load instruction words through the debug-memory request, and
release the CPU. It does not know expected architectural results.

The program path is explicit and program storage is initialized to RV32I NOPs
before `$readmemh`, preventing uninitialized words from becoming stimulus.
