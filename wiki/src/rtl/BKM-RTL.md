# RTL Best Known Methodology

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

Every MAS file that owns RTL must state the flop/state contract for the module.
Do not leave state implicit in source code. For each module, identify:

- registered outputs and internal `_q` state
- next-state `_d` signals
- reset value and reset domain
- enable/stall/flush behavior
- which macro pattern implements each ordinary flop
- any direct `always_ff` exception and why it is not a normal macro case

Reviewers should be able to read the MAS and know which state is expected to
exist before reading the SystemVerilog implementation.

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

## Naming And Pipeline Convention

RTL names should make timing and ownership obvious.

| Convention | Expected Meaning |
| --- | --- |
| `_d` / `_q` | Local next/current state where used. |
| `_Q100H` | Fetch-side or earliest pipeline stage. |
| `_Q101H` | Decode stage signals, such as `instruction_Q101H`. |
| `_Q102H` | Execute/control decision stage signals, such as `ctrl_Q102H`. |
| `_Q103H` | Memory access stage signals, such as `ma_ctrl_Q103H` and `cpu_addr_Q103H`. |
| `_Q104H` | Writeback/retirement stage signals, such as `wb_ctrl_Q104H` and `retire_Q104H`. |

Do not invent new timing suffixes when an existing pipeline stage convention
applies. If the pipeline changes, update the HAS/MAS specs and affected code
together.

Pipeline suffixes are required at module boundaries once the pipeline stage is
known. A signal that crosses a stage boundary should carry the destination
stage suffix unless the interface is explicitly unstaged, such as a static
configuration, reset, clock, or asynchronous external pin. Examples:

- decode-stage instruction payloads use `_Q101H`
- execute-stage control/data payloads use `_Q102H`
- memory-stage load/store payloads use `_Q103H`
- writeback and retirement payloads use `_Q104H`

If a module contains both combinational next-state and registered current-state
forms for the same concept, prefer `<name>_d` and `<name>_q` locally, then use
the stage suffix on the exported staged interface.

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

## Module MAS Required Sections

Every RTL module or grouped subsystem MAS must include these sections before the
implementation issue can close:

| Section | Required Content |
| --- | --- |
| Purpose | What hardware responsibility the module owns and what it does not own. |
| Interface | Clock/reset, inputs, outputs, typed package records, valid/ready/stall/flush behavior, and external side effects. |
| Expected Behavior | Cycle-level behavior, request/response timing, ordering assumptions, error behavior, and reset behavior. |
| Flops And State | All state elements, reset values, enable/stall/flush rules, and the macro used to implement ordinary flops. |
| Assertions | Range, protocol, X-checking, onehot, stability, and illegal-condition assertions expected through shared macros. |
| Package Dependencies | Parameters, enums, structs, functions, and memory-map constants consumed from packages. |
| DV Hooks | Retire/trace signals, monitors, debug visibility, or component-test hooks used by DV. |
| Known Deferrals | Stubbed behavior and the issue that must fill it. |

This applies to CPU modules, UART/debug modules, PS2 modules, VGA modules,
memory wrappers, and FPGA-facing wrappers. Grouped subsystem MAS files may
cover several small helper modules, but each module still needs its own
interface, behavior, and flop/state entry.

## Structural Expectations

| Area | Expected Style |
| --- | --- |
| CPU top | Keep `rv_cpu.sv` as the integration boundary. |
| Datapath | Keep fetch/decode/execute/memory/writeback behavior reviewable through grouped datapath contracts. |
| Control | Keep decode, stall, flush, hazard, trap, and redirect policy centralized enough to reason about. |
| Memory subsystem | Treat IMEM, DMEM, MMIO, UART/debug, and VGA-visible memory as one memory-map contract. |
| VGA | VGA scanout/display behavior has its own MAS, while VGA text/font memory is also referenced by the memory subsystem MAS. |
| UART/PS2 | Use grouped subsystem MAS files rather than one spec per helper module. |

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Local duplicate constants | Breaks the package as single source of truth. |
| Ad hoc `always_ff` everywhere | Makes reset/enable/state behavior inconsistent and harder to review. |
| `ifdef` logic inside normal RTL flow | Spreads build modes through implementation instead of centralizing policy. |
| Untyped bundles | Loses intent that should be captured by packed structs/enums. |
| Unstaged signal names | Makes pipeline timing and scoreboard/debug interpretation ambiguous. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/rtl/BKM-RTL.md` | This file: RTL philosophy, macros, naming, and MAS requirements. |
| `wiki/src/rtl/HAS.md` | High-level RTL architecture specification. |
| `wiki/src/rtl/MAS/` | Module architecture specs grouped by subsystem. |
| `wiki/src/rtl/reference/` | Bootstrap reference hints for packages, macros, and interfaces. |
| `src/rtl/common/` | Shared packages and `macros.svh`. |
| `src/rtl/rv_cpu/` | CPU RTL implementation. |
| `src/rtl/uart_ctrl/` | UART/debug RTL implementation. |
| `src/rtl/ps2_keyboard/` | PS2/input RTL implementation. |

Package ownership, sequential macros, pipeline stage suffixes (`_Q100H` through
`_Q104H`), and MAS required sections are part of this BKM.

## First Validation Issues

| Area | Issue | Expected Outcome |
| --- | --- | --- |
| Minimal RTL package, macros, and compile target | 09 | `rv_pkg.sv`, `macros.svh`, and first compile path validated. |
| CPU HAS/MAS and package contracts | 11 | HAS/MAS contracts expanded from reference hints. |
| CPU datapath baseline | 12 | Datapath modules match MAS and naming policy. |
| UART/debug RTL | 22 | UART subsystem MAS and implementation aligned. |

## How Issues Should Reference This BKM

Name `wiki/src/rtl/BKM-RTL.md` for any RTL implementation or review issue.
Also name the concrete HAS/MAS/reference spec paths being filled or validated,
such as `wiki/src/rtl/MAS/MAS_rv_cpu.md`. Use
`wiki/src/rtl/reference/module-interface-map.md` and the package/macro reference
hints before defining new module contracts.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Package ownership | New shared constants/types/functions are in `rv_pkg.sv` or another justified package. |
| Macro use | Ordinary sequential state uses `macros.svh` macros. |
| Assertions | Important protocol/range/control assumptions are checked through shared assertion macros. |
| Naming | Stage suffixes and signal ownership are clear. |
| Spec alignment | HAS/MAS files evolve with RTL changes in the same workshop issue. |
