# RTL Implementation Hint Pack

Purpose: summarize the mature FROG RTL style that should influence `frog-bui` without replacing issue-driven implementation and review.

## Strong Hints

| Area | Hint |
| --- | --- |
| Package first | Build `src/rtl/rv_cpu/rv_pkg.sv` early and make it the single source for shared constants, enums, packed structs, memory map, CSR IDs, MMIO offsets, VGA constants, and trace/debug records. |
| Typed interfaces | Prefer packed structs from `rv_pkg` for CPU pipeline/control/memory/MMIO/debug/VGA interfaces instead of loose bundles of unrelated wires. |
| Sequential style | Use common macros from `src/rtl/common/macros.svh` for ordinary state flops; document exceptions for memories, CDC, reset synchronizers, vendor primitives, and special generated logic. |
| Naming | Ports use `_i`/`_o`; next/current state uses `_d`/`_q`; pipeline signals use stage suffixes such as `_Q101H`, `_Q102H`, `_Q103H`, `_Q104H` once the pipeline exists. |
| Module split | Keep `rv_cpu.sv` as integration. Put fetch, decode, control, execute, load/store, memory access, writeback, CSR, MMIO, UART debug, and VGA behavior in reviewable modules. |
| Verification hook | RTL should emit committed non-speculative instruction events that the DV scoreboard can compare against the RV32I reference model. |
| FPGA path | Board wrappers should connect typed FPGA/VGA/UART/MMIO interfaces and keep generated Quartus/SOF/MIF artifacts out of source control. |

## Reference Files

- `rv-pkg-reference.md`: mature package contract and full package reference.
- `sequential-macros-reference.md`: common RTL macros expected by the BKM.
- `module-interface-map.md`: exact mature module declarations.
- `uart-ctrl-pkg-reference.md`: UART debug protocol package reference.
