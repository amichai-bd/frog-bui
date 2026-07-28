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
| `rv_if` | `clk`, `rst`, `debug_pc_rst`, `t_if_ctrl`, branch target, IMEM instruction; emits IMEM request, `instruction_Q101H`, `pc_Q101H`, and `instruction_valid_Q101H`. | Maintains fetch PC, requests IMEM words, captures instruction/PC into decode, and redirects on branch/trap/debug reset. Q100H and Q101H share a cycle because the IMEM read is combinational, so `pc_Q101H` equals `pc_Q100H`. The PC only advances once the first fetch is valid, so the instruction at `RV_RESET_PC` is not skipped. | PC and instruction-valid flops use `DFF_RST_VAL`/`DFF_RST`; no direct `always_ff` expected. | `fetch_pc_aligned`, `fetch_instruction_valid_known`, `fetch_pc_stable_when_held`. | `RV_RESET_PC`, `t_if_ctrl`, `t_fetch_record`, `t_instruction_record`. | Fetch monitor sees PC/instruction stream before retire comparison. | Synchronous IMEM timing arrives with the memory subsystem in issue #14. |
| `rv_dec` | Consumes `t_dec_ctrl`, the narrow `ready_Q101H` stage advance enable, PC/instruction, and `t_wb2rf_req`; emits staged PC, instruction, source data, and immediate. | Owns register-file read, x0 behavior, immediate construction, and decode-to-execute payload registration. | Register file uses `DFF_MEM_RST`; stage payload flops use `DFF_RST_EN` gated by `ready_Q101H`. | `decode_instruction_known`, `decode_imm_known`, `decode_payload_stable_when_held`. | `t_dec_ctrl`, `t_wb2rf_req`, `t_imm_sel`, register widths. | Register read/write visibility for directed tests. | Immediate coverage for the remaining formats in issue #15. |
| `rv_regfile` | Two read addresses, `t_wb2rf_req`, and two read data outputs. | Stores x1-x31, hardwires x0 to zero, and bypasses the in-flight Q104H write into the same-cycle Q101H reads so a producer three instructions ahead is still visible. | Storage uses `DFF_MEM_RST`; the bypass is combinational. | `regfile_rs1_addr_known`, `regfile_rs2_addr_known`, `regfile_x0_zero`, `regfile_no_x0_bypass`, `regfile_no_x0_bypass_rs2`. | `t_wb2rf_req`, `RV_REG_ZERO`, `RV_REG_COUNT`. | Register state visibility for end-of-test comparison. | None outstanding for the baseline register file. |
| `rv_exe` | Consumes `t_exe_ctrl`, operands, immediate, instruction, Q103H/Q104H forwarding data, and CSR response; emits branch decision/target, staged ALU/CSR/store results. | Owns operand forwarding, ALU, branch compare, jump target, CSR write-data selection, and execute-to-memory payload. Forwarded operands feed the ALU, the branch compare, the CSR write data, and the store data so every consumer sees the same operand value. | Execute result flops use `DFF_RST_EN` gated by `ctrl.ready_Q102H`; ALU/compare remain combinational. | `exe_alu_op_known`, `exe_alu_out_known`, `exe_fwd_rs1_data_known`, `exe_fwd_rs2_data_known`, `exe_alu_out_stable_when_held`, `exe_branch_target_aligned`. | `t_exe_ctrl`, `t_execute_result`, `t_alu_op`, `t_branch_kind`, `t_csr_resp`. | Branch/ALU result sampling for component tests. | Full ALU/branch coverage in issue #15. |
| `rv_ma` | Consumes `t_ma_ctrl`, ALU/store/CSR results, PC+4, and load data; emits `t_core2mem_req`, request valid, `wb_data_Q103H`, and `pre_wb_data_Q104H`. | Converts memory-stage payloads into memory requests and chooses pre-writeback data. | Pre-writeback payload flops use `DFF_RST_EN`; no direct `always_ff` expected. | Memory byte-enable legal for width, request known when valid, stable request while stalled. | `t_ma_ctrl`, `t_core2mem_req`, `t_mem_cmd`, `t_mem_access_width`, `t_wb_sel`. | Memory effect fields feed `t_retire`. | Issue #14 owns memory subsystem integration; issue #15 owns load/store coverage. |
| `rv_wb` | Consumes `t_wb_ctrl`, `pc_Q104H`, `instruction_Q104H`, `pc_plus4_Q104H`, `alu_out_Q104H`, `csr_rd_data_Q104H`, and `dmem_rd_data_Q104H`; emits `t_wb2rf_req`, `t_retire`, and `retire_valid_Q104H`. | Selects final writeback data from `t_wb_sel`, suppresses x0 writes, and builds the committed retire trace. Commit qualification is consumed from `t_wb_ctrl.retire_valid_Q104H`, not re-derived. | Purely combinational; the Q103H-to-Q104H payload staging lives in `rv_cpu` until `rv_ma` lands. | `wb_sel_known`, `wb_retire_valid_known`, `wb_no_x0_write`, `wb_no_write_without_retire`, `wb_retire_fields_known`. | `t_wb_ctrl`, `t_wb2rf_req`, `t_retire`, `t_wb_sel`, `RV_REG_ZERO`. | Primary reference-model and scoreboard event source. | Memory and trap retire fields in issues #14-#15; comparison strengthened in issues #17-#18. |

## Retire Dataflow Contract

`rv_wb` builds `t_retire` from writeback-stage PC, instruction, register
writeback, memory effect, and trap fields. Control qualifies
`retire_valid_Q104H`. The datapath must preserve enough staged information that
the retire record describes the committed instruction without DV peeking into
private pipeline timing.

## Retire Dataflow Ownership After Issue #13

`rv_cpu` is an integration shell. It instantiates the stages, stages the Q103H
payload into Q104H on behalf of the not-yet-implemented `rv_ma`, and publishes
`retire_Q104H`/`retire_valid_Q104H` from `rv_wb`. It no longer holds control
flops, expands the execute-stage control record by hand, or builds the retire
record itself.

The Q104H forwarding source is the final selected writeback value
(`wb2rf_req_Q104H.wb_data_Q104H`), not the raw ALU result, so load and CSR
results forward correctly as soon as issues #14 and #15 make the decoder select
them.

## Issue #13 Datapath Changes

| Module | Change |
| --- | --- |
| `rv_if.sv` | Consumes the renamed `sel_next_pc_branch_target_Q102H`, gates PC advance on the first valid fetch, and drops the unused `branch_target_already_fetching_Q102H` hook now that redirect policy is decided. |
| `rv_regfile.sv` | Adds the Q104H-write to Q101H-read bypass. |
| `rv_dec.sv` | Payload flops become `DFF_RST_EN` gated by `ready_Q101H`. |
| `rv_exe.sv` | Adds Q103H/Q104H operand forwarding feeding the ALU, branch compare, CSR write data, and store data; payload flops gated by `ctrl.ready_Q102H`; the branch-target alignment assertion is now qualified by branch class. |
| `rv_wb.sv` | New module owning writeback selection, x0 suppression, and the retire record. |
| `rv_cpu.sv` | Reduced to stage wiring plus the Q103H-to-Q104H payload staging that `rv_ma` will take over. |

Memory subsystem, CSR, trap, and full RV32I coverage remain owned by issues
#14-#15. Memory requests stay inactive, so the retire record's memory and trap
fields are still zero.
