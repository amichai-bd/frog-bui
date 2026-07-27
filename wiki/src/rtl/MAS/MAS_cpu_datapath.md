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
| Decode | `_Q101H` | `rv_if`, `rv_dec`, `rv_ctrl_decode` | Instruction, PC, source register indexes. |
| Execute | `_Q102H` | `rv_dec`, `rv_exe`, `rv_csr` | Operands, immediate, branch/ALU/CSR decisions. |
| Memory | `_Q103H` | `rv_exe`, `rv_ma` | ALU result, store data, memory request, pre-writeback. |
| Writeback | `_Q104H` | `rv_ma`, `rv_wb` | Load data, writeback request, retire trace. |

Registered datapath state uses the stage suffix directly, while a combinational
value feeding state in the same stage uses the `next_` prefix. For example,
fetch owns `pc_Q100H` and `next_pc_Q100H`; a decode valid flop may use
`valid_Q101H` and `next_valid_Q101H`. D-based alternatives such as `pc_D100H`
are prohibited. Cross-stage transfers still use the source and destination
stage names directly, such as ``DFF(signal_Q102H, signal_Q101H, clk)``.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_if` | `clk`, `rst`, `debug_pc_rst`, `t_if_ctrl`, branch target, IMEM instruction; emits IMEM request, `instruction_Q101H`, `pc_Q101H`, valid, and branch-target tracking. | Maintains fetch PC, requests IMEM words, captures instruction/PC into decode, and redirects on branch/trap/debug reset. | PC and instruction-valid flops use `DFF_RST_VAL`/`DFF_RST_EN`; no direct `always_ff` expected. | PC known/aligned, held fetch stable during stall, no decode valid immediately after reset. | `RV_RESET_PC`, `t_if_ctrl`, `t_fetch_record`, `t_instruction_record`. | Fetch monitor sees PC/instruction stream before retire comparison. | Issue #12 implements baseline fetch. |
| `rv_dec` | Consumes decode control, PC/instruction, and `t_wb2rf_req`; emits staged PC, instruction, source data, and immediate. | Owns register-file read, x0 behavior, immediate construction, and decode-to-execute payload registration. | Register file uses `DFF_MEM` or documented memory inference; stage payload flops use `DFF_RST_EN`. | x0 reads as zero, x0 writes ignored, staged outputs stable while stalled. | `t_decode_ctrl`, `t_wb2rf_req`, `t_imm_sel`, register widths. | Register read/write visibility for directed tests. | Register-file implementation and immediate coverage in issue #12. |
| `rv_exe` | Consumes `t_exe_ctrl`, operands, immediate, instruction, forwarding/writeback data, and CSR response; emits branch decision/target, staged ALU/CSR/store results. | Owns ALU, branch compare, jump target, CSR write-data selection, and execute-to-memory payload. | Execute result flops use `DFF_RST_EN`; ALU/compare may remain combinational. | ALU op known, branch condition known, redirect target aligned. | `t_exe_ctrl`, `t_execute_result`, `t_alu_op`, `t_branch_kind`, `t_csr_resp`. | Branch/ALU result sampling for component tests. | Full ALU/branch behavior in issues #12, #13, and #15. |
| `rv_ma` | Consumes `t_ma_ctrl`, ALU/store/CSR results, PC+4, and load data; emits `t_core2mem_req`, request valid, `wb_data_Q103H`, and `pre_wb_data_Q104H`. | Converts memory-stage payloads into memory requests and chooses pre-writeback data. | Pre-writeback payload flops use `DFF_RST_EN`; no direct `always_ff` expected. | Memory byte-enable legal for width, request known when valid, stable request while stalled. | `t_ma_ctrl`, `t_core2mem_req`, `t_mem_cmd`, `t_mem_access_width`, `t_wb_sel`. | Memory effect fields feed `t_retire`. | Issue #14 owns memory subsystem integration; issue #15 owns load/store coverage. |
| `rv_wb` | Consumes `t_wb_ctrl`, valid, ready, PC/instruction, pre-writeback, and load data; emits `t_wb2rf_req`, `t_retire`, and retire valid. | Selects final writeback data, suppresses x0 writes, and builds committed retire trace. | Retire and writeback flops use `DFF_RST_EN`; direct `always_ff` not expected. | No retire when invalid/killed, no x0 write enable, retire fields known when valid. | `t_wb_ctrl`, `t_wb2rf_req`, `t_retire`, `t_reg_writeback`. | Primary reference-model and scoreboard event source. | Issue #13 finalizes commit policy; issues #17-#18 strengthen comparison. |

## Retire Dataflow Contract

`rv_wb` builds `t_retire` from writeback-stage PC, instruction, register
writeback, memory effect, and trap fields. Control qualifies
`retire_valid_Q104H`. The datapath must preserve enough staged information that
the retire record describes the committed instruction without DV peeking into
private pipeline timing.

## Issue #12 Baseline Implementation

Issue #12 adds the first hosted-safe datapath RTL slice:

| Module | Implemented Baseline |
| --- | --- |
| `rv_if.sv` | Maintains `RV_RESET_PC`, emits `imem_word_addr_Q100H`, steps PC by 4 when ready, and exposes `pc_Q101H`, `instruction_Q101H`, and `instruction_valid_Q101H`. |
| `rv_ctrl_decode.sv` | Produces `t_ctrl` for baseline ALU, LUI, AUIPC, and branch-class instructions using package-owned opcode, funct, immediate, ALU, branch, and writeback names. |
| `rv_regfile.sv` | Provides two asynchronous read ports, one `t_wb2rf_req` write port, and hardwired x0 suppression. |
| `rv_dec.sv` | Builds I/S/B/U/J immediates, reads register operands, and registers PC/instruction/operand/immediate payloads into `_Q102H`. |
| `rv_exe.sv` | Computes ALU results, branch condition/target values, CSR write data, and Q103 payloads for early observation. |
| `rv_cpu.sv` | Wires fetch, control-decode, decode, execute, baseline ALU writeback, and an early `t_retire` event stream. |

This baseline intentionally omits full stall/flush/hazard, memory subsystem,
CSR, trap, branch redirect, and final writeback policy. Those remain owned by
issues #13-#15. Until then, fetch advances sequentially, memory requests are
held inactive, and the retire hook is suitable for observing instruction
progression and ALU/register writeback smoke behavior rather than full RV32I
architectural confidence.
