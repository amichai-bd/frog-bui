# RTL High-Level Architecture Specification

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

## Module Ownership

The initial module ledger is `wiki/src/rtl/MAS/module-interface-ledger.md`.
It assigns expected CPU, memory, UART/debug, PS2, VGA, and FPGA-wrapper modules
to grouped MAS files. Most entries remain planned until their ordered issues,
but new RTL modules must either use an existing ledger slot or update the
ledger and owning MAS in the same PR.

## Validation

Run the bootstrap RTL target after package, macro, or ledger-affecting changes:

```text
python tools/build/frog_builder.py -rtl_compile
```

At issue #9 this target always runs a hosted static source-contract check. With
`-simulator`, it also tries to compile `rv_pkg.sv` with a generated smoke module
that includes `macros.svh` when `vlib` and `vlog` are available. The simulator
compile uses a local temp mirror so tools that cannot write under a Unicode
workspace path can still validate the source. Hosted runners without simulator
tools use the static result.
