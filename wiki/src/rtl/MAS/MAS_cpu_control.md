# CPU Control

This page defines the grouped CPU control architecture contract for instruction classification, pipeline steering, hazards, stalls, flushes, traps, debug hold, and retire qualification.

Use this page before implementing or reviewing the related RTL module or subsystem. Focus on the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.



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
| `rv_ctrl` | Also consumes `t_csr_resp csr_resp_Q102H`; other ports are unchanged. | Decodes claimed RV32I, forward-compatible FENCE/FENCE.I `funct3` classes, all six CSR encodings, and `mret`; flags other SYSTEM/reserved encodings illegal; pipelines control Q101H-Q104H; and owns branch/trap redirect, flush, stall, debug hold, cause staging, and retire qualification. | `dec_ctrl_Q102H/Q103H/Q104H`, valid bits, trap bits, and trap cause use `DFF_RST_EN`; no direct `always_ff`. | Existing known/stability/memory assertions plus `rv_ctrl_no_competing_redirects`. | Existing control types plus `t_csr_resp` and CSR/fence/cause constants. | Retire validity/trap fields; focused FENCE legality, wrong-path, illegal, and misalignment programs. | Interrupts and broader privileged behavior only. |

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
| `trap_redirect_Q102H` | Valid, ready, non-stalled/non-held Q102H CSR response redirect. | Selects aligned `mtvec`/`mepc`; trap and `mret` beat sequential flow. |
| `flush_Q101H` | Branch/jump or qualified trap/`mret` redirect. | Clears the younger slot, including an illegal wrong-path word. |
| `load_use_hazard_Q102H` | A valid Q103H load writing a non-`x0` register that a Q102H consumer reads through `uses_rs1`/`uses_rs2`. | Holds Q101H/Q102H and inserts a Q103H bubble. |

A stalled branch is still reading a pending load result, so its condition is not
trustworthy yet. `branch_taken_Q102H` is therefore suppressed while
`load_use_hazard_Q102H` is asserted and the redirect happens on the replayed
Q102H cycle. Issue #14 decodes loads into `MEM_CMD_READ`, so the hazard is live.

## Forwarding And Bypass Ownership

Source addresses are captured at the Q101H/Q102H boundary; operands are read
during Q102H and written back in Q104H. Coverage is split by distance:

| Producer Distance | Producer Location When Consumer Is In Q102H | Owning Module |
| --- | --- | --- |
| 1 | Q103H | `rv_exe` forwards `wb_data_Q103H`. |
| 2 | Q104H | `rv_exe` forwards `wb_data_Q104H`; `rv_regfile` also provides a coherent same-cycle write-to-read bypass. |
| 3 or more | Written to the register file | Plain register read. |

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

All six CSR encodings, illegal SYSTEM behavior, `mret`, forward-compatible
FENCE/FENCE.I legality, and causes 0/4/6 are implemented. A trap redirect suppresses the
same-slot branch redirect, kills the younger Q101H word, pipelines the selected
cause with the faulting instruction, and suppresses register/data-memory side
effects. Legal FENCE/FENCE.I decode as effect-free sequential instructions;
their reserved operand fields are ignored, while MISC-MEM `funct3=010..111`
remain illegal. Interrupts and privileged expansion stay later.
Issue #14 filled load/store decode; issue #15 added JAL/JALR and corrected
branch funct3 mapping (`RV_FUNCT3_BEQ`/`BLT`/…).
