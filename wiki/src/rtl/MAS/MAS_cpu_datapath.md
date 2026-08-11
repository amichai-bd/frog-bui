# Module Architecture Specification: CPU Datapath

## TLDR

This page is about Module Architecture Specification: CPU Datapath. This page define the grouped CPU datapath contract for fetch, decode/register file, execute, memory access, load/store request construction, and writeback.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the grouped CPU datapath contract for fetch, decode/register
file, execute, memory access, load/store request construction, and writeback.

## Purpose

Datapath modules own values and transformations. Control modules own whether a
value is valid, stalled, flushed, killed, or selected for redirect.

## Stage Inventory

| Stage | Suffix | Modules | Main Payload |
| --- | --- | --- | --- |
| Fetch | `_Q100H` | `rv_if` | PC request to IMEM. |
| Decode | `_Q101H` | `rv_if`, `rv_dec`, `rv_ctrl` | Instruction, PC, source register indexes. |
| Execute | `_Q102H` | `rv_dec`, `rv_exe`, `rv_csr` | Operands, immediate, branch/ALU/CSR decisions. |
| Memory | `_Q103H` | `rv_exe`, `rv_ma` | ALU result, store data, memory request, pre-writeback. |
| Writeback | `_Q104H` | `rv_ma`, `rv_wb` | Load data, writeback request, retire trace. |

Fetch and decode share one cycle in the current contract: the IMEM read is
combinational, so `rv_if` drives `pc_Q101H` from `pc_Q100H` and the instruction
response is decoded in the same cycle. A branch resolved in Q102H therefore
leaves exactly one wrong-path instruction to flush.

This inventory owns stage timing. All signal spelling, state/next-state,
role-vocabulary, and formatting rules come from `wiki/src/rtl/BKM-RTL.md`.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_if` | `clk`, `rst`, `debug_pc_rst`, `t_if_ctrl`, branch target, IMEM instruction; emits IMEM request, `instruction_Q101H`, `pc_Q101H`, and `instruction_valid_Q101H`. | Maintains fetch PC, requests IMEM words, captures instruction/PC into decode, and redirects on branch/trap/debug reset. Q100H and Q101H share a cycle because the IMEM read is combinational, so `pc_Q101H` equals `pc_Q100H`. The PC only advances once the first fetch is valid, so the instruction at `RV_RESET_PC` is not skipped. | PC and instruction-valid flops use `DFF_RST_VAL`/`DFF_RST`; no direct `always_ff` expected. | `fetch_pc_aligned`, `fetch_instruction_valid_known`, `fetch_pc_stable_when_held`. | `RV_RESET_PC`, `t_if_ctrl`, `t_fetch_record`, `t_instruction_record`. | Fetch monitor sees PC/instruction stream before retire comparison. | Combinational IMEM read is the architectural decision that preserves the shared Q100H/Q101H cycle and the one-instruction branch-flush contract; do not make the fetch path synchronous without reworking that contract. |
| `rv_dec` | Consumes `t_dec_ctrl`, the narrow `ready_Q101H` stage advance enable, PC/instruction, and `t_wb2rf_req`; emits staged PC, instruction, source data, and immediate. | Owns register-file read, x0 behavior, immediate construction, and decode-to-execute payload registration. | Register file uses `DFF_MEM_RST`; stage payload flops use `DFF_RST_EN` gated by `ready_Q101H`. | `decode_instruction_known`, `decode_imm_known`, `decode_payload_stable_when_held`. | `t_dec_ctrl`, `t_wb2rf_req`, `t_imm_sel`, register widths. | Register read/write visibility for directed tests. | Immediate coverage for the remaining formats in issue #15. |
| `rv_regfile` | Two read addresses, `t_wb2rf_req`, and two read data outputs. | Stores x1-x31, hardwires x0 to zero, and bypasses the in-flight Q104H write into the same-cycle Q101H reads so a producer three instructions ahead is still visible. | Storage uses `DFF_MEM_RST`; the bypass is combinational. | `regfile_rs1_addr_known`, `regfile_rs2_addr_known`, `regfile_x0_zero`, `regfile_no_x0_bypass`, `regfile_no_x0_bypass_rs2`. | `t_wb2rf_req`, `RV_REG_ZERO`, `RV_REG_COUNT`. | Register state visibility for end-of-test comparison. | None outstanding for the baseline register file. |
| `rv_exe` | Consumes `t_exe_ctrl`, operands, immediate, instruction, Q103H/Q104H forwarding data, and CSR response; emits branch decision/target, staged ALU/CSR/store results. | Owns operand forwarding, ALU, branch compare, jump target, CSR write-data selection, and execute-to-memory payload. Forwarded operands feed every consumer. During a load-use replay it preserves the resolved operands as fallbacks while a completing Q104H load retains forwarding priority. | Execute result flops use `DFF_RST_EN` gated by `ctrl.ready_Q102H`; held-operand data uses `DFF_RST_EN` on `load_use_stall_Q102H` and its valid state uses `DFF_RST`. ALU/compare remain combinational. | `exe_alu_op_known`, `exe_alu_out_known`, `exe_fwd_rs1_data_known`, `exe_fwd_rs2_data_known`, `exe_held_operand_valid_known`, `exe_alu_out_stable_when_held`, `exe_branch_target_aligned`. | `t_exe_ctrl`, `t_execute_result`, `t_alu_op`, `t_branch_kind`, `t_csr_resp`. | Branch/ALU sampling plus the compiled-software load-use/MMIO sequence. | Full ALU/branch coverage in issue #15. |
| `rv_ma` | Consumes `t_ma_ctrl`, ALU/store/CSR results, PC+4; emits `t_core2mem_req`, request valid, `wb_data_Q103H`, `pre_wb_data_Q104H`, and the staged Q104H PC/instruction/request. | Builds the core memory request, chooses every non-memory pre-writeback value, and owns the Q103H-to-Q104H datapath boundary. | Payload and request flops use `DFF_RST_EN` gated by `ctrl.ready_Q103H`; no direct `always_ff`. | Memory byte-enable legal for width, request known when valid, stable payload while held. | `t_ma_ctrl`, `t_core2mem_req`, `t_mem_cmd`, `t_wb_sel`. | Staged request feeds `t_retire.mem_*`. | Issue #15 owns misaligned-access traps and broader load/store coverage. |
| `rv_wb` | Consumes `t_wb_ctrl`, `pc_Q104H`, `instruction_Q104H`, `pre_wb_data_Q104H`, `dmem_rd_data_Q104H`, and the staged memory request; emits `t_wb2rf_req`, `t_retire`, and `retire_valid_Q104H`. | Selects final writeback data (`WB_SEL_MEM` vs pre-writeback), suppresses x0 writes, and builds the committed retire trace including memory-effect fields. Commit qualification is consumed from `t_wb_ctrl.retire_valid_Q104H`, not re-derived. | Purely combinational; Q103H-to-Q104H staging lives in `rv_ma`. | `wb_sel_known`, `wb_retire_valid_known`, `wb_no_x0_write`, `wb_no_write_without_retire`, `wb_retire_fields_known`, `wb_retire_mem_effect_legal`. | `t_wb_ctrl`, `t_wb2rf_req`, `t_retire`, `t_core2mem_req`, `t_wb_sel`, `RV_REG_ZERO`. | Primary reference-model and scoreboard event source. | Trap retire fields in issue #15; comparison strengthened in issues #17-#18. |

## Retire Dataflow Contract

`rv_wb` builds `t_retire` from writeback-stage PC, instruction, register
writeback, memory effect, and trap fields. Control qualifies
`retire_valid_Q104H`. The datapath must preserve enough staged information that
the retire record describes the committed instruction without DV peeking into
private pipeline timing.

## Retire Dataflow Ownership After Issue #14

`rv_cpu` is an integration shell. It instantiates the stages, including
`rv_ma`, and publishes `retire_Q104H`/`retire_valid_Q104H` from `rv_wb`. It
holds no control flops, expands no execute-stage control record by hand, and
does not own the Q103H-to-Q104H payload boundary.

Forwarding sources are the selected writeback values for their stages:
`wb_data_Q103H` from `rv_ma` and `wb2rf_req_Q104H.wb_data_Q104H` from `rv_wb`.
Loads therefore forward through the existing `rv_exe` paths with no extra
forwarding mux once decode selects `WB_SEL_MEM`.

When a Q102H consumer is replayed for a Q103H load, an unrelated source may
have been forwarded by an older Q104H producer on the first stalled cycle. That
producer retires before the load completes, so `rv_exe` records both resolved
operands while `load_use_stall_Q102H` is high. On replay, live Q103H/Q104H
forwarding still wins over the saved fallback. This preserves both sources for
compiled sequences such as IMEM `LBU` followed by an MMIO `SW` without NOPs.

## Issue #14 Datapath Changes

| Module | Change |
| --- | --- |
| `rv_ma.sv` | New module: builds `t_core2mem_req`, selects non-memory pre-writeback data, and stages the Q103H-to-Q104H boundary. |
| `rv_wb.sv` | Consumes `pre_wb_data_Q104H` plus load data; publishes retire `mem_*` fields from the staged request. |
| `rv_cpu.sv` | Instantiates `rv_ma`, publishes `core2dmem_ready_Q103H`, and drops the temporary no-dmem-request guard. |
| `rv_if.sv` | Unchanged timing: combinational IMEM read remains the architectural fetch contract. |

CSR, trap, and full RV32I coverage remain owned by issue #15. UART/VGA/PS2
device behavior remains with their peripheral issues.
