# rv_cpu

Ownership: CPU RTL implementation.

Module ownership:

- `rv_pkg.sv` owns shared constants, enums, records, and helpers, including the
  RTL mirror of `cfg/memory_map.yaml`.
- `rv_if.sv` owns the fetch PC, branch-target redirect, and fetch validity.
- `rv_ctrl.sv` owns instruction classification, the Q101H-to-Q104H control
  pipeline, branch redirect, flush, stall, debug hold, and retire qualification.
- `rv_regfile.sv` owns register storage, x0 suppression, and the Q104H-to-Q102H
  write-to-read bypass.
- `rv_dec.sv` owns immediate construction and register operand staging.
- `rv_exe.sv` owns operand forwarding, the ALU, and branch decision/target.
- `rv_ma.sv` owns the data-memory request, pre-writeback selection, and the
  Q103H-to-Q104H datapath boundary.
- `rv_wb.sv` owns writeback selection, x0 write suppression, and the retire record.
- `rv_imem.sv` owns instruction memory with a combinational fetch read.
- `rv_dmem_ram.sv` owns the data-memory storage array.
- `rv_ls.sv` owns region decode, byte-lane positioning, and load extraction.
- `rv_mmio.sv` owns the MMIO register shell and board-visible I/O mirror.
- `rv_vga_subsystem/` owns VGA text/font storage, 640x480 timing, and text
  scanout at 25 MHz.
- `rv_memory_subsystem.sv` fans fetch, CPU, and host traffic across the
  memory-map regions.
- `rv_cpu.sv` wires the pipeline stages and publishes the memory and retire
  interfaces.

CSR, trap behavior, full RV32I decode coverage, and PS2 FIFO behavior arrive in
later ordered issues. UART host/control protocol control and VGA storage/scanout are
implemented. See
`wiki/src/rtl/MAS/MAS_cpu_datapath.md`, `wiki/src/rtl/MAS/MAS_cpu_control.md`,
and `wiki/src/rtl/MAS/MAS_memory_subsystem.md`.

All CPU RTL follows the authoritative naming, stage, layout, and commenting
convention in `wiki/src/rtl/BKM-RTL.md`.
