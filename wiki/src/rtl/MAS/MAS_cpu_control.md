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

`rv_ctrl` is one module that owns both instruction classification and pipeline
steering. Issue #12 implemented the decode half; issue #13 added the steering
half to the same module rather than introducing a second control module.

### Why Decode And Steering Share One Module

The alternative was a pure combinational `rv_dec_ctrl` feeding a sequential
`rv_ctrl`. That split was rejected for issue #13:

| Reason | Detail |
| --- | --- |
| No real interface | The boundary would be crossed by exactly one record, `t_dec_ctrl` plus its valid bit. A module port list around a single struct is bookkeeping, not an abstraction. |
| No reuse | There is one CPU and one decoder instance. A separate module buys nothing at elaboration. |
| Steering needs the staged records | `load_use_hazard_Q102H`, `branch_taken_Q102H`, and the forwarding enables all read `dec_ctrl_Q102H`/`Q103H`/`Q104H`, which only exist after staging. A standalone decoder would have no part in the interesting logic and the split would put the producer and every consumer of `t_dec_ctrl` on opposite sides of a port list. |
| No verification value | `wiki/src/dv/verification_plan.md` compares the architectural retire stream, not private pipeline signals. DV never binds to a decode module, so exposing one does not improve coverage. |
| Matches the reference | The reference CPU keeps decode and control in one `rv_ctrl`, and issue #87 renamed `rv_ctrl_decode.sv` to `rv_ctrl.sv`, collapsing the two planned names into one. |

The file stays navigable because decode and steering are separate labeled
sections in a fixed order: instruction fields, funct3 decode, class decode,
control record construction, then hazards, control pipeline, commit
qualification, and the per-stage control outputs.

Revisit trigger: if issue #15's full RV32I decode makes `rv_ctrl.sv` unwieldy,
the decode half is already a self-contained combinational section whose only
output is `dec_ctrl_Q101H`. It can be lifted into its own module then without
touching any other module's ports.

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_ctrl` | Consumes `clk`, `rst`, `debug_halt_req`, `instruction_valid_Q101H`, `instruction_Q101H`, and `branch_cond_met_Q102H`; emits `t_dec_ctrl dec_ctrl_Q101H`, `ctrl_valid_Q101H`, `ready_Q101H`, `t_if_ctrl if_ctrl`, `t_exe_ctrl exe_ctrl_Q102H`, `t_ma_ctrl ma_ctrl_Q103H`, `t_wb_ctrl wb_ctrl_Q104H`, and `debug_halt_ack`. | Decodes opcode/funct fields into ALU, branch, memory, CSR, writeback, source-use, and illegal-instruction controls, then pipelines that record from Q101H to Q104H while owning branch redirect, flush, load-use stall, debug hold, and retire qualification. Load/store widths drive width-relative `dmem_byte_en_Q103H` and `dmem_sign_ext_Q103H`; address-based lane shifting stays in `rv_ls`. | `dec_ctrl_Q102H`/`dec_ctrl_Q103H`/`dec_ctrl_Q104H` and their valid bits use `DFF_RST_EN`; no direct `always_ff`. | `rv_ctrl_branch_taken_known`, `rv_ctrl_retire_valid_known`, `rv_ctrl_no_redirect_during_stall`, `rv_ctrl_no_retire_while_held`, `rv_ctrl_ctrl_stable_while_held`, `rv_ctrl_ctrl_stable_while_stalled`, `rv_ctrl_no_dual_dmem_command`, `rv_ctrl_dmem_byte_en_legal`, `rv_ctrl_no_store_writeback`. | `t_opcode`, `t_decode_class`, `t_dec_ctrl`, `t_imm_sel`, `t_alu_op`, `t_branch_kind`, `t_mem_cmd`, `t_wb_sel`, `t_pc_sel`, `t_csr_op`, `t_if_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, `t_wb_ctrl`. | Publishes the decisions that make `retire_valid_Q104H` deterministic, plus negative decode and illegal-instruction trace. | Full RV32I decode coverage and trap/CSR redirect in issue #15. |

## Valid, Stall, Flush, And Kill Policy

| Condition | Control Contract |
| --- | --- |
| Reset | Clears all valid bits and suppresses retire. |
| Debug hold | Stops new fetch immediately, drains any Q102H-Q104H memory operation through the shared memory path, then asserts `debug_halt_ack` and freezes every stage. No retire event is published while acknowledged/held; non-memory in-flight work resumes without loss or duplication after resume. |
| Stall | Holds the affected stage's payload and control stable and sends a bubble to the younger stage; must not duplicate retire events. |
| Flush/kill | Clears younger speculative valid bits after branch, jump, trap, or debug reset. |
| Trap | The faulting instruction may retire as a trap event only if the CSR contract marks it architecturally committed. |

## Redirect And Hazard Contract

`rv_if` presents Q100H and Q101H in the same cycle, so a branch resolved in
Q102H leaves exactly one wrong-path instruction in Q101H:

| Decision | Equation | Consumer |
| --- | --- | --- |
| `branch_taken_Q102H` | Valid Q102H payload that is a taken branch or a jump, and not currently stalled. | `if_ctrl.sel_next_pc_branch_target_Q102H` selects `branch_target_Q102H` in `rv_if`. |
| `flush_Q101H` | Equals `branch_taken_Q102H`. | Clears the Q102H valid bit so the wrong-path instruction never writes a register or retires. |
| `load_use_hazard_Q102H` | A valid Q103H load writing a non-`x0` register that a Q102H consumer reads through `uses_rs1`/`uses_rs2`. | Holds Q101H/Q102H and inserts a Q103H bubble. |

A stalled branch is still reading a pending load result, so its condition is not
trustworthy yet. `branch_taken_Q102H` is therefore suppressed while
`load_use_hazard_Q102H` is asserted and the redirect happens on the replayed
Q102H cycle. Issue #14 decodes loads into `MEM_CMD_READ`, so the hazard is live.

## Forwarding And Bypass Ownership

Because operands are read in Q101H and written back in Q104H, a producer one,
two, or three instructions ahead of its consumer is not yet visible in the
register file. Coverage is split by distance:

| Producer Distance | Producer Location When Consumer Is In Q102H | Owning Module |
| --- | --- | --- |
| 1 | Q103H | `rv_exe` forwards `wb_data_Q103H`. |
| 2 | Q104H | `rv_exe` forwards `wb_data_Q104H`. |
| 3 | Already retired, write not yet landed | `rv_regfile` bypasses the Q104H write into the Q101H read. |
| 4 or more | Written to the register file | Plain register read. |

Control supplies the comparison inputs through `t_exe_ctrl`
(`rs1_Q102H`, `rs2_Q102H`, `rd_Q103H`, `rd_Q104H`, `reg_write_en_Q103H`,
`reg_write_en_Q104H`). `reg_write_en_Q103H` excludes loads because a Q103H load
has no result to forward; the load-use stall covers that case instead.
`load_use_stall_Q102H` is also carried in `t_exe_ctrl` so `rv_exe` can preserve
an older resolved operand while the dependent source waits for Q104H. Control
continues to own the hazard decision; the datapath does not re-derive it.

## Commit Qualification Contract

`retire_valid_Q104H` is true only when the writeback-stage payload is valid,
not killed, not reset, not debug-held, and represents an architectural commit or
architectural trap. The final qualification is owned by control, carried in
`t_wb_ctrl.retire_valid_Q104H`, and consumed by `rv_wb`. `rv_wb` does not
re-derive it.

## Issue #13 Control Slice

Issue #13 gave `rv_ctrl` the Q101H-to-Q104H control pipeline, branch redirect,
flush, stall framework, debug-hold freeze, per-stage `ready` outputs, and commit
qualification. `rv_cpu` no longer holds loose control flops or expands the
execute-stage control record by hand.

Two contract corrections landed with it:

- `t_if_ctrl.sel_next_pc_alu_out_Q102H` became
  `sel_next_pc_branch_target_Q102H`, because the value it steers comes from the
  dedicated branch adder in `rv_exe`, not from the ALU.
- `rv_if` no longer advances the PC before the first fetch is marked valid. The
  previous behavior issued the instruction at `RV_RESET_PC` as invalid and then
  moved past it, so that instruction never retired.

Full RV32I decode coverage beyond the issue #15 baseline (CSR/SYSTEM/FENCE and
remaining branch unsigned variants in broader tests) stays in later issues.
Issue #14 filled load/store decode; issue #15 added JAL/JALR and corrected
branch funct3 mapping (`RV_FUNCT3_BEQ`/`BLT`/…).
