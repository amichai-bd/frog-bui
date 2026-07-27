# Module Architecture Specification: CPU Control

## TLDR

This page is about Module Architecture Specification: CPU Control. This page define the grouped CPU control architecture contract for instruction classification, pipeline steering, hazards, stalls, flushes, traps, debug hold, and retire qualification.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the grouped CPU control architecture contract for instruction
classification, pipeline steering, hazards, stalls, flushes, traps, debug hold,
and retire qualification.

## Purpose

CPU control owns decisions, not datapath arithmetic. It turns an instruction
into package-owned control records, advances valid bits, selects the next PC,
issues stall/flush/kill decisions, and qualifies the final retire event.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_ctrl_decode` | Consumes `instruction_valid_Q101H` and `instruction_Q101H`; emits `t_decode_ctrl ctrl_Q101H` and `ctrl_valid_Q101H`. | Decodes opcode/funct fields into ALU, branch, memory, CSR, writeback, source-use, and illegal-instruction controls. | Combinational in the baseline; no ordinary flops expected. | Known instruction input when valid; illegal encodings classified rather than X-propagated. | `t_opcode`, `t_decode_class`, `t_decode_ctrl`, `t_imm_sel`, `t_alu_op`, `t_branch_kind`, `t_mem_cmd`, `t_wb_sel`, `t_csr_op`. | Negative decode tests and scoreboard-visible illegal instruction trace. | Full RV32I decode coverage in issues #13 and #15. |
| `rv_ctrl` | Consumes debug request, decode inputs, branch/CSR redirect feedback; emits `t_if_ctrl`, `t_decode_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, `t_wb_ctrl`, valid signals, and debug ack. | Owns valid/stall/flush/kill propagation, branch/jump redirect, trap redirect, debug hold, and retire qualification. | Stage-valid, stall, flush, and debug-hold state use `DFF_RST` or `DFF_RST_EN`; direct `always_ff` is not expected. | Onehot/known PC select, no retire while killed, stable control while stalled, branch/trap redirect mutual exclusion. | `t_pipeline_flow`, `t_if_ctrl`, `t_decode_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, `t_wb_ctrl`, `t_pc_sel`. | Exposes control decisions that make retire-valid deterministic for the retirement tracker. | Detailed hazard matrix and bypass/stall policy in issue #13. |

## Valid, Stall, Flush, And Kill Policy

| Condition | Control Contract |
| --- | --- |
| Reset | Clears all valid bits and suppresses retire. |
| Debug hold | Acknowledges halt after the pipeline is held or drained; no new retire events while held. |
| Stall | Holds the affected stage's payload and control stable; must not duplicate retire events. |
| Flush/kill | Clears younger speculative valid bits after branch, jump, trap, or debug reset. |
| Trap | The faulting instruction may retire as a trap event only if the CSR contract marks it architecturally committed. |

## Commit Qualification Contract

`retire_valid_Q104H` is true only when the writeback-stage payload is valid,
not killed, not reset, not debug-held, and represents an architectural commit or
architectural trap. The final qualification is owned by control and consumed by
`rv_wb`/`rv_cpu`.

## Issue #12 Decode Slice

Issue #12 implements `rv_ctrl_decode.sv` as an early combinational decoder for
ALU, LUI, AUIPC, and branch-class instructions. It creates package-owned
`t_decode_ctrl` records and marks unsupported opcodes as illegal. The broader control
module, hazard handling, stall/flush equations, branch redirect, trap behavior,
and final retire qualification remain deferred to issue #13.
