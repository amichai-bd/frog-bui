# Module Architecture Specification: rv_cpu

## TLDR

This page is about Module Architecture Specification: rv_cpu. This page define the CPU integration boundary that connects the RV32I pipeline, CSR block, memory subsystem, debug hold/reset controls, and committed retire trace.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the CPU integration boundary that connects the RV32I pipeline,
CSR block, memory subsystem, debug hold/reset controls, and committed retire
trace.

## Purpose

`rv_cpu.sv` owns CPU integration, not instruction implementation details. It
instantiates or connects the fetch/decode/execute/memory/writeback datapath,
control, CSR, and external memory-facing interfaces named in
`wiki/src/rtl/MAS/module-interface-ledger.md`.

`rv_cpu.sv` does not own FPGA board pins, UART packet framing, PS2 protocol
decode, or VGA scanout internals. Those are owned by their grouped subsystem
MAS files and later issues.

## Interface

The public interface follows the live ownership ledger in
`wiki/src/rtl/MAS/module-interface-ledger.md`:

| Port Group | Contract |
| --- | --- |
| Clock/reset | `clk` and active-high synchronous `rst` for CPU pipeline state. |
| Debug control | `debug_halt_req`, `debug_pc_rst`, and `debug_halt_ack` coordinate with `rv_uart_debug_ctrl`; debug hold suppresses new retire events. |
| IMEM | `imem_word_addr_Q100H` and `imem_rd_en_Q100H` request fetch words; `imem_instruction_Q101H` returns the fetch result. |
| DMEM | `core2dmem_req_Q103H` plus valid request data memory/MMIO access; `dmem_rd_data_Q104H` returns load data. |
| Retire trace | `retire_Q104H` and `retire_valid_Q104H` expose committed architectural events to DV. |

Typed request, response, control, and trace records come from `rv_pkg.sv`.
Loose scalar ports are kept only for clocks, reset, debug booleans, and simple
external memory handshakes.

## Expected Behavior

The CPU starts at `RV_RESET_PC`. Fetch uses `_Q100H`, decode uses `_Q101H`,
execute/control decisions use `_Q102H`, memory access uses `_Q103H`, and
writeback/retirement uses `_Q104H`.

`rv_cpu.sv` wires branch, jump, trap, debug reset, stall, flush, and kill
signals between control and datapath. It must not emit a retire event while
reset is asserted, debug hold is active, the instruction is killed, or a younger
speculative instruction is being flushed.

Those decisions belong to `rv_ctrl`, not to CPU top. `rv_cpu.sv` consumes
`t_if_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, and `t_wb_ctrl` and routes them to the
owning stage; it does not derive valid, stall, flush, redirect, or commit
qualification itself.

## Flops And State

CPU top should contain only integration state that cannot live cleanly in a
submodule. Ordinary CPU top flops use `DFF_RST`, `DFF_RST_VAL`, or
`DFF_RST_EN` from `src/rtl/common/macros.svh`. Any direct `always_ff` exception
must be documented here before implementation.

The only CPU-top state is the Q103H-to-Q104H payload staging (`pc`,
`instruction`, `pc_plus4`, `alu_out`, `csr_rd_data`) that `rv_ma` takes over in
issue #14. It uses `DFF_RST_EN` gated by `ma_ctrl_Q103H.ready_Q103H`.

## Assertions

Expected CPU-top assertions use shared macros:

| Assertion | Intent |
| --- | --- |
| `FROG_ASSERT_KNOWN` | No unknown control, request-valid, or retire-valid signals after reset. |
| `FROG_ASSERT_STABLE_WHEN` | Held pipeline outputs stay stable while a stall holds the stage. |
| `FROG_ASSERT_NEVER` | No retire while reset/debug hold/kill is active. |

## Package Dependencies

`rv_cpu.sv` imports `rv_pkg::*` for memory-map constants, typed pipeline
records, memory/debug request records, CSR records, and `t_retire`.

## DV Hooks

The committed retire stream is the architectural comparison boundary. DV
consumers must not depend on private forwarding or hazard timing. The retire
record carries PC, instruction, register writeback, memory effect, and trap
fields as defined in `t_retire`.

## Known Deferrals

| Deferral | Follow-Up |
| --- | --- |
| Trap, CSR redirect, and load-use stall activation | Issues #14-#15. |
| `rv_ma` taking over the Q103H-to-Q104H payload staging | Issue #14. |
| Memory subsystem shell and MMIO address behavior | Issue #14. |
| RV32I instruction coverage and stronger DV comparison | Issues #15-#18. |

## Issue #12 Baseline Integration

`rv_cpu.sv` now instantiates `rv_if`, `rv_ctrl`, `rv_dec`, and `rv_exe`
with a minimal internal ALU writeback path. It exposes:

| Output | Baseline Meaning |
| --- | --- |
| `imem_word_addr_Q100H` / `imem_rd_en_Q100H` | Sequential instruction fetch from `RV_RESET_PC`, held when debug halt is requested. |
| `retire_Q104H` / `retire_valid_Q104H` | Early committed-event hook carrying PC, instruction, register destination/data, and zeroed memory/trap fields. |
| `core2dmem_req_Q103H` / valid | Held inactive until issue #14 implements the memory subsystem path. |

The baseline honors reset and debug-halt retire suppression. Full control,
branch redirect, hazard/stall/flush, CSR, memory, and final writeback policy
remain deferred to the follow-up issues named above.
