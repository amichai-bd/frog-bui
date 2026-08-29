# CPU Testbench BFM

`rv_cpu_bfm` owns cycle-level access to `rv_cpu_tb_if`. Its tasks initialize
reset/debug state, load instruction words through the host-memory request, and
release the CPU. It does not know expected architectural results.

The program path is explicit and program storage is initialized to RV32I NOPs
before `$readmemh`, preventing uninitialized words from becoming stimulus.

## SoC Software Adapter

`soc_software_harness` is the sole adapter for controlled backdoor setup. It
poisons and loads IMEM, DMEM, VGA text, and VGA font while reset is asserted,
then verifies manifest-derived loaded boundaries and IMEM padding. Selector test
tops call its tasks and contain no direct memory-hierarchy writes.

The same adapter drives PS/2 only at the public serialized pins. A frame task
emits start, eight data bits, odd parity, and stop with bounded timing; the
console sequence waits for reset release and software enable before injection.
Host reads use the public host request/response contract; halt remains an explicit observation control.
