# rv_cpu

Ownership: CPU RTL implementation.

Issue #12 adds the first fetch/decode/execute datapath baseline:

- `rv_pkg.sv` owns shared constants, enums, records, and helpers.
- `rv_if.sv` owns reset PC and sequential fetch observation.
- `rv_ctrl_decode.sv` owns the early control record for baseline ALU classes.
- `rv_regfile.sv` owns register storage and x0 suppression.
- `rv_decode.sv` owns immediate construction and register operand staging.
- `rv_exe.sv` owns ALU and branch-target computation.
- `rv_cpu.sv` wires the baseline and exposes an early retire hook.

Full branch, stall, flush, CSR, memory, writeback, and scoreboard behavior
arrives in later ordered issues. See `wiki/src/rtl/MAS/MAS_cpu_datapath.md`.

All CPU RTL follows the authoritative naming, stage, layout, and commenting
convention in `wiki/src/rtl/BKM-RTL.md`.
