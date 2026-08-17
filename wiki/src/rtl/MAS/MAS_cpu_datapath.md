# CPU Datapath

This page defines the grouped CPU datapath contract for fetch, decode/register file, execute, memory access, load/store request construction, and writeback.

Use this page before implementing or reviewing the related RTL module or subsystem. Focus on the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.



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
| `rv_dec` | Consumes `t_dec_ctrl`, the narrow `ready_Q101H` stage advance enable, PC/instruction, and `t_wb2rf_req`; emits staged PC, instruction, source data, and immediate. | Owns x0-aware register-file access, immediate construction, and decode-to-execute payload registration. It captures source addresses at the Q101H/Q102H boundary, then exposes the corresponding asynchronous operand data during Q102H so the M9K fetch and register-file mux do not share one half-cycle timing path. | Register file uses `DFF_MEM_RST`; source addresses and other stage payloads use `DFF_RST_EN` gated by `ready_Q101H`. | `decode_instruction_known`, `decode_imm_known`, `decode_address_stable_when_held`. | `t_dec_ctrl`, `t_wb2rf_req`, `t_imm_sel`, register widths. | Register read/write visibility for directed tests. | Immediate coverage for the remaining formats in issue #15. |
| `rv_regfile` | Two Q102H read addresses, `t_wb2rf_req`, and two Q102H read data outputs. | Stores x1-x31, hardwires x0 to zero, and bypasses the in-flight Q104H write into same-cycle Q102H reads. | Storage uses `DFF_MEM_RST`; the read and bypass are combinational. | `regfile_rs1_addr_known`, `regfile_rs2_addr_known`, `regfile_x0_zero`, `regfile_no_x0_bypass`, `regfile_no_x0_bypass_rs2`. | `t_wb2rf_req`, `RV_REG_ZERO`, `RV_REG_COUNT`. | Register read/write visibility for directed tests. | None outstanding for the baseline register file. |
| `rv_exe` | Consumes `t_exe_ctrl`, operands, instruction context, forwarding, and `t_csr_resp`; emits branch results, `t_csr_req`, `t_csr_trap_req`, and staged `t_csr_trace`. | Builds CSR sources, computes branch/data addresses, detects taken-target and width-relative data misalignment, selects cause/value, qualifies illegal/mret requests once, and stages CSR values. | Payload and CSR trace flops use `DFF_RST_EN` gated by ready; ALU/CSR/exception formation is combinational. | Existing execute assertions plus misaligned control/load/store trap assertions. | Execute types plus memory command/width and CSR request/trap/response/trace records. | All claimed instruction kinds and causes 0/4/6 execute in the focused suite; scoreboard consumes committed trace only. | Interrupts and broader privileged exceptions. |
| `rv_ma` | Consumes `t_ma_ctrl`, ALU/store/CSR results, PC+4; emits `t_core2mem_req`, request valid, `wb_data_Q103H`, `pre_wb_data_Q104H`, and the staged Q104H PC/instruction/request. | Builds the core memory request, chooses every non-memory pre-writeback value, and owns the Q103H-to-Q104H datapath boundary; control suppresses a faulting request before it reaches memory. | Payload and request flops use `DFF_RST_EN` gated by `ctrl.ready_Q103H`; no direct `always_ff`. | Memory byte-enable legal for width, request known when valid, stable payload while held. | `t_ma_ctrl`, `t_core2mem_req`, `t_mem_cmd`, `t_wb_sel`. | Staged request feeds `t_retire.mem_*`; misalignment tests prove no write mutation. | Region-fault and bus-error exceptions. |
| `rv_wb` | Also consumes staged `t_csr_trace`. | Publishes CSR pre/new values and the control-qualified trap/cause exactly once in `t_retire`; every trap suppresses register writeback. | Purely combinational; staging stays in `rv_ma`. | Existing assertions plus committed trace knownness. | Existing types plus `t_csr_trace`. | Primary independent model/scoreboard boundary and exact trap-count source. | Interrupts and broader privileged exceptions. |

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

Issue #130 implements CSR/trap/`mret` dataflow without changing stage timing.
Issue #134 extends the same request/response path with exception-valid, cause,
and value fields. `rv_exe` detects misalignment before memory/redirect side
effects; legal FENCE/FENCE.I require no datapath state and flow to one ordinary
retire. Pipeline depth and combinational IMEM timing remain unchanged.
Peripheral behavior remains separately owned.

## Issue #133 Register-File Structural Closure

`rv_regfile` retains 32 x RV_XLEN architectural entries with explicit `[0:RV_REG_COUNT-1]` ranges, two asynchronous reads, one Q104H write, x0 hardwiring, and same-cycle Q104H-to-Q101H bypass priority. `-regfile_smoke` procedurally checks x0/write suppression, every legal address, simultaneous reads, write/read collision, back-to-back writes, reset, and simulatable unknown addresses (140 checks). Existing RV32I control cases cover producer distances one, two, and three; the latter exercises the register-file bypass.
