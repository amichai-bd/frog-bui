# RTL High-Level Architecture Specification

## TLDR

This page defines the high-level RTL architecture specification for the clean FROG rebuild.

Use this page when working on RTL architecture, packages, pipeline behavior, shared macros, or module contracts. The main thing to notice is how typed package ownership, staged naming, assertions, and retire/trace visibility keep the CPU reviewable.

Purpose: define the high-level RTL architecture specification for the clean
FROG rebuild.

## Overview

The RTL source tree is organized around a typed RV32I CPU package, shared
sequential/assertion macros, grouped module architecture specs, and
builder-owned validation targets. The first source contract is intentionally
small but real:

| Path | Contract |
| --- | --- |
| `src/rtl/rv_cpu/rv_pkg.sv` | Shared RV32I/platform constants, memory-map constants, enums, structs, reset values, and helper functions. |
| `src/rtl/common/macros.svh` | Shared sequential-state and assertion macro vocabulary. |
| `wiki/src/rtl/MAS/module-interface-ledger.md` | Planned module groups, expected module names, and owning MAS files. |

`cfg/memory_map.yaml` is the checked-in seed for IMEM, DMEM, MMIO,
UART/debug, VGA text, and VGA font regions. `rv_pkg.sv` mirrors that seed for
RTL consumers until later issues add generated synchronization.

## Scope

This HAS owns the high-level RTL contracts and the relationship between source
files, BKM rules, MAS ownership, and builder validation. Detailed cycle
behavior lives in the grouped MAS files under `wiki/src/rtl/MAS/`.

Out of scope for this HAS are DV environment internals, software runtime APIs,
FPGA board pin assignments, and tool UX details except where they constrain RTL
source contracts.

## Issue #31 DE10-Lite Integration Boundary

`frog_cpu_de10_lite_top` is the physical-board integration boundary. It keeps
CPU/platform behavior inside the existing typed RTL modules and only binds
`t_fpga_inputs`, `t_fpga_outputs`, `t_vga_outputs`, UART/debug, clocks, reset,
and physical pins. The CPU/platform domain uses the 50 MHz reference; VGA uses
the declared 25 MHz wrapper output. Reset asserts asynchronously from active-low
`KEY[0]` and releases through independent two-flop synchronizers in each domain.

The wrapper modules and their direct `always_ff` clock/reset exceptions are
specified in `wiki/src/rtl/MAS/MAS_fpga_wrappers.md`. Physical pin ownership
lives under `wiki/src/fpga/de10_lite/`, not in this HAS.

## Package Contract

`rv_pkg.sv` is the single source of truth inside RTL for:

| Category | Examples |
| --- | --- |
| Widths and reset values | `RV_XLEN`, `RV_INSN_W`, `RV_ADDR_W`, `RV_REG_IDX_W`, `RV_RESET_PC`. |
| Memory-map constants | IMEM, DMEM, MMIO, UART/debug, VGA text, and VGA font base/size values. |
| Decode/control enums | ALU op, ALU source select, immediate kind, branch kind, memory command/width, writeback select, PC select, and decode class. |
| Interface records | Fetch/instruction records, `t_if_ctrl`, decode/control records, `t_exe_ctrl`, execute result, `t_ma_ctrl`, memory/MMIO request/response, writeback, debug memory, FPGA/VGA, CSR, and retire trace records. |
| Helper functions | MMIO request alignment, byte merge, and load-data extraction helpers. |

Later modules should import `rv_pkg::*` and reuse these definitions instead of
creating duplicate localparams or private structs.

## Macro Contract

`src/rtl/common/macros.svh` owns ordinary sequential state macros:
`DFF`, `DFF_RST`, `DFF_RST_VAL`, `DFF_EN`, `DFF_RST_EN`, `DFF_MEM`, and
`DFF_MEM_RST`.

It also owns assertion macros: `FROG_ASSERT`, `FROG_ASSERT_NO_RST`,
`FROG_ASSERT_NEVER`, `FROG_ASSERT_KNOWN`, and
`FROG_ASSERT_STABLE_WHEN`.

Direct `always_ff` usage is reserved for exceptions documented in the owning
MAS, such as CDC synchronizers, vendor primitives, reset synchronizers, or
special memory inference.

## Pipeline Naming

Pipeline-stage suffixes are reserved before the pipeline modules appear:

| Suffix | Stage |
| --- | --- |
| `_Q100H` | Fetch side or earliest pipeline stage. |
| `_Q101H` | Decode stage. |
| `_Q102H` | Execute/control decision stage. |
| `_Q103H` | Memory access stage. |
| `_Q104H` | Writeback and retirement stage. |

Static configuration, clocks, resets, and asynchronous external pins do not use
pipeline suffixes.

This table is an architectural timing contract. The authoritative spelling,
state/next-state, role vocabulary, and formatting rules live only in
`wiki/src/rtl/BKM-RTL.md`; this HAS does not redefine them.

## Module Ownership

The initial module ledger is `wiki/src/rtl/MAS/module-interface-ledger.md`.
It assigns expected CPU, memory, UART/debug, PS2, VGA, and FPGA-wrapper modules
to grouped MAS files. Most entries remain planned until their ordered issues,
but new RTL modules must either use an existing ledger slot or update the
ledger and owning MAS in the same PR.

Issue #11 expands the CPU contract without implementing the pipeline. The CPU
is decomposed as:

| Group | Owning Spec | Responsibility |
| --- | --- | --- |
| CPU top | `wiki/src/rtl/MAS/MAS_rv_cpu.md` | Integrate pipeline, CSR, memory subsystem, debug hold/reset, and committed retire trace. |
| Datapath | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | Fetch, decode/register-file, execute, memory-access, and writeback data movement. |
| Control | `wiki/src/rtl/MAS/MAS_cpu_control.md` | Instruction classification, valid/stall/flush/kill policy, branch/trap/debug steering, and retire qualification. |
| CSR | `wiki/src/rtl/MAS/MAS_rv_csr.md` | Machine CSR state, trap response, counters, and CSR read/write legality. |
| Memory subsystem | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | IMEM, DMEM, MMIO, VGA text/font windows, debug memory access, and platform fanout. |

`rv_cpu.sv` remains the CPU integration boundary. Pipeline behavior is not
monolithic: later implementation issues should fill the planned modules in the
ledger using typed records from `rv_pkg.sv`, stage suffixes `_Q100H` through
`_Q104H`, and the reset/stall/flush contracts in the owning MAS.

Issue #12 adds the first CPU datapath baseline under `src/rtl/rv_cpu/`: fetch
(`rv_if`), control decode (`rv_ctrl`), register file (`rv_regfile`),
decode/register-read (`rv_dec`), execute (`rv_exe`), and the `rv_cpu`
integration shell. This slice is intentionally hosted-safe and observable: it
supports sequential fetch, baseline ALU/LUI/AUIPC/branch decoding, register
operand reads, immediate construction, ALU result staging, register writeback,
and early `t_retire` events. Later slices implemented stall/flush/hazard,
memory, the bounded CSR/trap path, and final branch/trap redirect behavior.

## Issue #13 Control And Writeback

Issue #13 makes the pipeline execute real control flow. `rv_ctrl` grows from a
combinational decoder into the single control module that also pipelines the
control record from `_Q101H` to `_Q104H` and owns branch redirect, flush, the
stall framework, debug hold, and commit qualification. A new `rv_wb` module owns
writeback selection, x0 suppression, and the committed retire record.

Two structural rules follow from that split:

| Rule | Consequence |
| --- | --- |
| Control decides, datapath computes | `rv_cpu` holds no control flops and derives no valid/stall/flush/redirect term; it routes `t_if_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, and `t_wb_ctrl` to the owning stage. |
| Read-after-write is covered by distance | `rv_exe` forwards from `_Q103H` and `_Q104H`; `rv_regfile` bypasses the `_Q104H` write into the same-cycle `_Q101H` read. Together they cover every distance the pipeline can create, so no software NOP padding is required. |

A load-use replay preserves the consumer's already resolved operand fallbacks
inside `rv_exe`. Live Q103H/Q104H forwarding remains higher priority, so the
completing load updates its dependent source while an older source cannot age
out of the forwarding window during the stall.

The memory subsystem and full RV32I baseline are implemented by #14-#15.
Issue #130 completes the bounded machine CSR and synchronous illegal-trap path:

| Area | Implemented contract |
| --- | --- |
| Decode/execute | All six Zicsr encodings, pre-write value, register/immediate source, `rd=x0`, and zero-source suppression. |
| CSR owner | `rv_csr` owns bounded machine CSR state, 64-bit counters, inhibit, direct `mtvec`, trap capture, and `mret` target values. |
| Control | `rv_ctrl` remains the sole redirect/flush/stall/kill/retire-valid owner. |
| Retirement | `rv_wb` publishes CSR effects and one committed illegal trap; flushed/reset/debug-held instructions never publish. |
| Software/DV | Public trap ABI plus executable recovery with independent retire comparison. |

## Issue #14 Memory Subsystem Shell

Issue #14 connects the memory-facing side of the pipeline:

| Change | Contract |
| --- | --- |
| `rv_ma` | Owns Q103H request construction and the Q103H-to-Q104H datapath boundary. |
| `rv_memory_subsystem` | Fans fetch, core, and debug traffic across IMEM/DMEM/MMIO/VGA windows. |
| Combinational IMEM read | Remains the architectural fetch timing decision so Q100H/Q101H stay shared and a taken branch still flushes exactly one wrong-path instruction. |
| Address map | `cfg/memory_map.yaml` stays the seed; `wiki/project/system-architecture.md` names the contract; `rv_pkg.sv` / `memory_map.h` consume it. |
| Implemented devices | UART/debug control (#22-#23) and VGA storage/scanout (#24) occupy their decoded windows. |
| PS2 input | Issue #27 connects synchronized serial receive, an eight-entry event FIFO, sticky diagnostics, and pop-on-read MMIO behavior. |

## Issue #24 VGA Text Display

Issue #24 implements the display boundary without taking ownership of the
later board top or application demos:

| Change | Contract |
| --- | --- |
| Text storage | 4096-byte CPU/debug-writable dual-clock RAM; the visible 80x30 grid consumes the first 2400 bytes. |
| Font storage | 4096-byte CPU/debug-writable dual-clock RAM indexed as 256 glyphs x 16 rows x one byte. |
| Scanout | 25 MHz, 640x480 visible pixels inside an 800x525 raster; 8x16 glyphs and active-low sync. |
| Color/status | `VGA_TEXT_COLOR[7:4]` is foreground IRGB, `[3:0]` is background IRGB; status bits report visible, horizontal blank, and vertical blank after synchronization to `clk`. |
| CDC | Text/font memories are inferred dual-clock storage. Color is synchronized into the pixel domain and applied at a frame boundary; status bits are synchronized into the CPU domain. |
| Handoff | Board PLL/top wiring remains #31/#32, display libraries/demo remain #25/#26, and hardware acceptance remains #47. |

## Issue #27 PS2 Input

Issue #27 implements the receive-only keyboard path without changing CPU
pipeline timing or the address map:

| Change | Contract |
| --- | --- |
| Serial receive | Two-flop synchronized PS/2 clock/data are sampled on falling clock edges as start, eight LSB-first data bits, odd parity, and stop. |
| Event buffering | Eight typed FIFO entries retain scan code plus parity/frame flags; newest input is dropped on full and sets sticky overflow. |
| MMIO | `PS2_DATA` pops on an accepted read; `PS2_STATUS` exposes valid/count/full and sticky errors; `PS2_CONTROL` owns enable and write-one clear pulses. |
| Software | A nonblocking adapter feeds only clean scan codes into the existing Set-2 translator/console callback. |
| Handoff | CPU/SoC execution remains #28; pins, clocks, programming, and physical validation remain later FPGA work. |

## Issue #15 RV32I Baseline Smoke Coverage

Issue #15 makes directed CPU simulation meaningful for the implemented baseline:

| Category | Covered now |
| --- | --- |
| Arithmetic | `LUI`, `AUIPC`, `ADDI`, `ADD`, `SUB`, `XORI`, `ORI`, `ANDI`, `SLLI`, `SRLI`, `SRAI` |
| Branch | `BEQ`, `BNE`, `BLT`, `BGE` (taken and not-taken) with wrong-path flush |
| Jump | `JAL`, `JALR` with link writeback and redirect flush |
| Load/store | `SW`, `LW`, `LB`, `LBU`, plus load-use stall |

Builder entrypoint: `python tools/build/frog_builder.py -rv32i_smoke`. Failures
name the category in the log. Issue #130 adds CSR, illegal SYSTEM/traps, and
`mret`; FENCE, misaligned traps, and exhaustive ISA coverage remain separate.

## Issue #11 Package Expansion

The package now has enough early shared vocabulary for later modules to avoid
private encodings:

| Package Area | Required Names |
| --- | --- |
| Reset and memory map | `RV_RESET_PC`, `FROG_*_BASE_ADDR`, `FROG_*_SIZE_BYTES`, `MMIO_*_OFFSET`, VGA text/font dimensions and reset color. |
| Decode and control | `t_opcode`, `t_imm_sel`, `t_alu_op`, `t_alu_sel`, `t_branch_kind`, `t_mem_access_width`, `t_mem_cmd`, `t_wb_sel`, `t_pc_sel`, `t_decode_class`, `t_csr_op`. |
| Pipeline payloads | `t_fetch_record`, `t_instruction_record`, `t_decode_record`, `t_dec_ctrl`, `t_exe_payload`, `t_exe_ctrl`, `t_execute_result`, `t_ma_ctrl`, `t_wb_ctrl`, `t_pipeline_flow`. |
| Memory and MMIO | `t_core2mem_req`, `t_core2mem_resp`, `t_mmio_access`, `t_mmio_req`, `t_mmio_resp`, `t_mmio_regs`, `t_mmio_ps2_pulses`, `t_mmio_ps2_status`. |
| Debug and platform | `t_debug_mem_req`, `t_debug_mem_resp`, `t_fpga_inputs`, `t_fpga_outputs`, `t_vga_color`, `t_vga_outputs`, `t_vga_status`. |
| CSR and retire | `t_csr_req`, `t_csr_state`, `t_csr_trap_req`, `t_csr_resp`, `t_retire`, CSR IDs, CSR reset values, and trap-cause constants. |
| Helpers | `mem_addr_in_region`, `mem_region_from_addr`, `mem_word_index`, `mmio_access_from_req`, `mmio_merge_word`, `mmio_read_data_from_word`. |

The package mirrors `cfg/memory_map.yaml` for bootstrap. A later generated-map
issue may automate synchronization, but until then reviewers must check both
files when address-map constants change.

## Validation

Run the bootstrap RTL target after package, macro, or ledger-affecting changes:

```text
python tools/build/frog_builder.py -rtl_compile
```

This target always runs a hosted static source-contract check for the package,
macros, and CPU datapath baseline modules. With `-simulator`, it also tries to
compile the package, macros, datapath modules, and a generated `rv_cpu` smoke
wrapper when `vlib` and `vlog` are available. The simulator compile uses a local
temp mirror so tools that cannot write under a Unicode workspace path can still
validate the source. Hosted runners without simulator tools use the static
result.
