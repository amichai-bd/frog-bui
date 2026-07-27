# RTL Best Known Methodology

## TLDR

This page defines the RTL philosophy and implementation style expected by FROG workshop issues.

Use this page when working on RTL architecture, packages, pipeline behavior, shared macros, or module contracts. The main thing to notice is how typed package ownership, staged naming, assertions, and retire/trace visibility keep the CPU reviewable.

Purpose: define the RTL philosophy and implementation style expected by FROG workshop issues.

## Philosophy

RTL should be readable as a typed microarchitecture, not as disconnected local
constants and ad hoc sequential blocks. Shared architectural intent belongs in
common packages and macros. Modules should focus on behavior, dataflow, and
interfaces.

The workshop specs are broken into `HAS.md`, grouped `MAS_*.md` files, and this
BKM so future issues can evolve architecture, module contracts, and coding style
together.

## Single Source Of Truth

| Rule | Expected Implementation |
| --- | --- |
| Shared constants live in packages | Put ISA constants, memory-map constants, CSR constants, widths, reset values, and shared parameters in `src/rtl/rv_cpu/rv_pkg.sv`. |
| Shared types live in packages | Put structs and enums such as `t_fpga_inputs`, `t_vga_outputs`, `t_mmio_access`, control records, CSR records, and trace/retirement records in `rv_pkg.sv`. |
| Do not duplicate encodings locally | Avoid repeated opcode, ALU, immediate, CSR, MMIO, or memory-map localparams across modules once the package owns them. |
| Functions are shared when behavior is shared | Helpers such as MMIO word merge/read behavior belong in package functions when multiple blocks need the same contract. |

## Sequential Logic Style

Ordinary flops should use macros from `src/rtl/common/macros.svh` instead of
writing direct `always_ff` and nonblocking assignments in every module.

| Macro Pattern | Intended Use |
| --- | --- |
| `DFF` | Plain state flop. |
| `DFF_RST` | Reset-to-zero state flop. |
| `DFF_RST_VAL` | Reset-to-explicit-value state flop. |
| `DFF_EN` | Enable-controlled flop. |
| `DFF_RST_EN` | Reset plus enable flop. |
| `DFF_MEM` / `DFF_MEM_RST` | Array/register memory state patterns. |

The goal is not to hide RTL behavior from review. The goal is to make ordinary
sequential intent uniform so reviewers can focus on next-state logic, reset
policy, interfaces, and protocol behavior.

Direct `always_ff` is acceptable only when the behavior is deliberately outside
the normal macro contract, such as vendor primitives, CDC synchronizers,
special memory inference, or another documented exception.

## Macro And Assertion Policy

`src/rtl/common/macros.svh` owns common include guards, sequential macros, and
assertion macros. Compile-time conditionals should be centralized there when
possible. Avoid scattering `ifdef`/`ifndef` logic through normal RTL module
bodies.

Assertions should use the shared macros:

| Macro Pattern | Intended Use |
| --- | --- |
| `FROG_ASSERT` | Clocked assertion disabled by reset. |
| `FROG_ASSERT_NO_RST` | Clocked assertion without reset disable. |
| `FROG_ASSERT_NEVER` | Illegal-condition assertion. |
| `FROG_ASSERT_KNOWN` | Unknown/X checking. |
| `FROG_ASSERT_STABLE_WHEN` | Stability while held or stalled. |

Current code examples include control assertions in `rv_ctrl.sv` and VGA memory
range/byte-enable assertions in the VGA memory wrappers.

`macros.svh` must keep the include guard `FROG_MACROS_SVH`. Ordinary RTL may
include it directly, and package files should remain independent of the macro
file unless a module body needs the macro vocabulary.

## Naming And Pipeline Convention

RTL names should make timing and ownership obvious.

| Convention | Expected Meaning |
| --- | --- |
| `_Q100H` | Fetch-side or earliest pipeline stage. |
| `_Q101H` | Decode stage signals, such as `instruction_Q101H`. |
| `_Q102H` | Execute/control decision stage signals, such as `ctrl_Q102H`. |
| `_Q103H` | Memory access stage signals, such as `ma_ctrl_Q103H` and `cpu_addr_Q103H`. |
| `_Q104H` | Writeback/retirement stage signals, such as `wb_ctrl_Q104H` and `retire_Q104H`. |

The stage suffix advances when a signal is registered through a pipeline stage.
For example:

```text
DFF(signal_Q102H, signal_Q101H, clk)
```

The flop input `signal_Q101H` is a decode-stage value; after one flop its output
is the same logical signal one stage later, so it is named `signal_Q102H` at the
execute stage. The suffix tracks the stage where the value is valid. Reusing the
existing stage names instead of inventing new suffixes keeps timing and
ownership obvious. Static configuration, reset, clock, and asynchronous external
pins are unstaged and do not take a stage suffix.

### Same-Stage Next-State Naming

When registered state and the combinational value feeding it are meaningful in
the same pipeline stage, keep the stage suffix on both names and prefix the
combinational value with `next_`:

```systemverilog
logic [RV_ADDR_W-1:0] pc_Q100H;
logic [RV_ADDR_W-1:0] next_pc_Q100H;

`DFF(pc_Q100H, next_pc_Q100H, clk)
```

The canonical form is `next_signal_name_QXXXH`. `_QXXXH` identifies the stage
where the value is meaningful; the `next_` prefix identifies the combinational
next-state role. This applies consistently to plain, reset, enable, stall, and
flush-controlled state, for example:

```systemverilog
`DFF_RST_VAL(pc_Q100H, next_pc_Q100H, clk, rst, RV_RESET_PC)
`DFF_RST_EN(valid_Q101H, next_valid_Q101H, clk, advance_Q101H, rst, 1'b0)
```

Do not encode the next-state role with the letter `D`. Names such as
`pc_D100H`, `signal_DXXXH`, `signal_D`, and `signal_d` are prohibited. The `D`
in the macro signature ``DFF(Q, D, CLK)`` is only a formal macro argument; it
does not establish a legal RTL signal suffix. Do not introduce another timing
suffix for combinational state.

Typical staged payloads:

- decode-stage instruction payloads use `_Q101H`
- execute-stage control/data payloads use `_Q102H`
- memory-stage load/store payloads use `_Q103H`
- writeback and retirement payloads use `_Q104H`

## Committed Retire And DV Trace Contract

The CPU RTL must provide a clean architectural retire/trace contract for DV.
This is a source-level feature, not only a testbench convention.

| Rule | Expected RTL Behavior |
| --- | --- |
| Package-owned trace type | Retire records, instruction fields, register writeback fields, memory effects, and trap fields belong in `rv_pkg.sv` or another justified shared package. |
| Commit-only valid | `retire_valid` is asserted only for an instruction that completed and was not speculative, flushed, reset, debug-held, or killed before architectural commit. |
| Stable event fields | When `retire_valid` is asserted, PC, instruction, register writeback, memory/MMIO effect, and trap/exception fields reflect the committed instruction. |
| Pipeline naming | Retire signals use the writeback/retirement stage suffix, typically `_Q104H`, unless the HAS/MAS defines a different stage. |
| No private timing dependence | DV should not need private forwarding, stall, or bubble timing to compare CPU correctness. |

The reference model and scoreboard consume this committed event stream. If an
RTL issue changes branch, trap, debug, stall, or writeback behavior, it must
also preserve or update the retire contract in the affected HAS/MAS/DV specs.

## Structural Expectations

| Area | Expected Style |
| --- | --- |
| CPU top | Keep `rv_cpu.sv` as the integration boundary. |
| Datapath | Keep fetch/decode/execute/memory/writeback behavior reviewable through grouped datapath contracts. |
| Control | Keep decode, stall, flush, hazard, trap, and redirect policy centralized enough to reason about. |
| Memory subsystem | Treat IMEM, DMEM, MMIO, UART/debug, and VGA-visible memory as one memory-map contract. |
| VGA | VGA scanout/display behavior has its own MAS, while VGA text/font memory is also referenced by the memory subsystem MAS. |
| UART/PS2 | Use grouped subsystem MAS files rather than one spec per helper module. |

The initial package/macro contract is validated through the hosted builder
bootstrap target:

```text
python tools/build/frog_builder.py -rtl_compile
```

At issue #9 this target always runs a static source-contract check. It confirms
the required package, macro, enum, struct, and helper-function markers. With
`-simulator`, the same builder-owned target attempts to compile `rv_pkg.sv` with
a generated smoke module that includes `macros.svh`; hosted runners without
simulator tools use the static result.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Local duplicate constants | Breaks the package as single source of truth. |
| Ad hoc `always_ff` everywhere | Makes reset/enable/state behavior inconsistent and harder to review. |
| `ifdef` logic inside normal RTL flow | Spreads build modes through implementation instead of centralizing policy. |
| Untyped bundles | Loses intent that should be captured by packed structs/enums. |
| Unstaged signal names | Makes pipeline timing and scoreboard/debug interpretation ambiguous. |
| D-based next-state names | Confuses a macro formal argument with the stage convention; use `next_signal_name_QXXXH`. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/rtl/BKM-RTL.md` | This file: RTL philosophy, macros, naming, and assertions. |
| `wiki/src/rtl/HAS.md` | High-level RTL architecture specification. |
| `wiki/src/rtl/MAS/BKM-MAS.md` | MAS authoring methodology and required module sections. |
| `wiki/src/rtl/MAS/module-interface-ledger.md` | Initial ledger for planned RTL module groups and MAS ownership. |
| `wiki/src/rtl/MAS/` | Module architecture specs grouped by subsystem. |
| `src/rtl/common/` | Shared packages and `macros.svh`. |
| `src/rtl/rv_cpu/` | CPU RTL implementation. |
| `src/rtl/uart_ctrl/` | UART/debug RTL implementation. |
| `src/rtl/ps2_keyboard/` | PS2/input RTL implementation. |

Package ownership, sequential macros, and pipeline stage suffixes (`_Q100H`
through `_Q104H`) are part of this BKM. MAS authoring methodology lives in
`wiki/src/rtl/MAS/BKM-MAS.md`.

## How Issues Should Reference This BKM

Name `wiki/src/rtl/BKM-RTL.md` for any RTL implementation or review issue.
Also name the concrete HAS/MAS/reference spec paths being filled or validated,
such as `wiki/src/rtl/MAS/MAS_rv_cpu.md`. Use
`wiki/src/rtl/MAS/module-interface-ledger.md` before defining new module
contracts.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Package ownership | New shared constants/types/functions are in `rv_pkg.sv` or another justified package. |
| Macro use | Ordinary sequential state uses `macros.svh` macros. |
| Assertions | Important protocol/range/control assumptions are checked through shared assertion macros. |
| Naming | Stage suffixes and signal ownership are clear; same-stage combinational next-state values use `next_signal_name_QXXXH` and never D-based forms. |
| Spec alignment | HAS/MAS files evolve with RTL changes in the same workshop issue. |
