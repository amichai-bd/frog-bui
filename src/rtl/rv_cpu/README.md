# rv_cpu

Ownership: CPU RTL implementation.

Module ownership:

- `rv_pkg.sv` owns shared constants, enums, records, and helpers.
- `rv_if.sv` owns the fetch PC, branch-target redirect, and fetch validity.
- `rv_ctrl.sv` owns instruction classification, the Q101H-to-Q104H control
  pipeline, branch redirect, flush, stall, debug hold, and retire qualification.
- `rv_regfile.sv` owns register storage, x0 suppression, and the Q104H-to-Q101H
  write-to-read bypass.
- `rv_dec.sv` owns immediate construction and register operand staging.
- `rv_exe.sv` owns operand forwarding, the ALU, and branch decision/target.
- `rv_wb.sv` owns writeback selection, x0 write suppression, and the retire record.
- `rv_cpu.sv` wires the stages and stages the Q103H payload into Q104H until
  `rv_ma` lands.

CSR, memory subsystem, trap behavior, and full RV32I decode coverage arrive in
later ordered issues. See `wiki/src/rtl/MAS/MAS_cpu_datapath.md` and
`wiki/src/rtl/MAS/MAS_cpu_control.md`.

All CPU RTL follows the authoritative naming, stage, layout, and commenting
convention in `wiki/src/rtl/BKM-RTL.md`.
