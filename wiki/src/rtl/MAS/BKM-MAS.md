# MAS Best Known Methodology

## TLDR

This page defines how Module Architecture Specifications (MAS) are written so each RTL module or grouped subsystem documents its contract before implementation. RTL coding style lives in `wiki/src/rtl/BKM-RTL.md`; this file covers MAS structure and authoring expectations.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.

Purpose: define how Module Architecture Specifications (MAS) are written so each
RTL module or grouped subsystem documents its contract before implementation.
RTL coding style lives in `wiki/src/rtl/BKM-RTL.md`; this file covers MAS
structure and authoring expectations.

## Required Module Sections

Every RTL module or grouped subsystem MAS should include these sections before
the implementation issue can close:

| Section | Required Content |
| --- | --- |
| Purpose | What hardware responsibility the module owns and what it does not own. |
| Interface | Clock/reset, inputs, outputs, typed package records, valid/ready/stall/flush behavior, and external side effects. |
| Expected Behavior | Cycle-level behavior, request/response timing, ordering assumptions, error behavior, and reset behavior. |
| Flops And State | All state elements, reset values, enable/stall/flush rules, and the macro used to implement ordinary flops. |
| Assertions | Range, protocol, X-checking, onehot, stability, and illegal-condition assertions expected through shared macros. |
| Package Dependencies | Parameters, enums, structs, functions, and memory-map constants consumed from packages. |
| DV Hooks | Retire/trace signals, monitors, debug visibility, or component-test hooks used by DV. |
| Known Deferrals | Stubbed behavior and the follow-up that must fill it. |

This applies to CPU modules, UART/debug modules, PS2 modules, VGA modules,
memory wrappers, and FPGA-facing wrappers. Grouped subsystem MAS files may cover
several small helper modules, but each module still needs its own interface,
behavior, and flop/state entry.

## Flop And State Contract

A MAS that owns RTL should make the module's state explicit instead of leaving
it implicit in source code. For each module, identify:

- registered outputs and internal registered state
- the next-state value feeding each flop, named
  `next_signal_name_QXXXH` when it is combinational state for that same stage
- reset value and reset domain
- enable/stall/flush behavior
- which macro pattern implements each ordinary flop
- any direct `always_ff` exception and why it is not a normal macro case

Reviewers should be able to read the MAS and know which state is expected to
exist before reading the SystemVerilog implementation.

MAS files must not specify D-based next-state names such as `signal_DXXXH`,
`signal_D`, or `signal_d`. `_QXXXH` owns the pipeline-stage meaning and the
`next_` prefix owns the combinational next-state meaning, as defined by
`wiki/src/rtl/BKM-RTL.md`. The `D` formal parameter of a shared DFF macro does
not create an exception to this signal naming rule.

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/rtl/MAS/BKM-MAS.md` | This file: MAS authoring methodology and required sections. |
| `wiki/src/rtl/MAS/` | Module architecture specs grouped by subsystem. |
| `wiki/src/rtl/HAS.md` | High-level RTL architecture the MAS files decompose. |
| `wiki/src/rtl/BKM-RTL.md` | RTL coding style, macros, naming, and assertions. |

## How Issues Should Reference This BKM

Name `wiki/src/rtl/MAS/BKM-MAS.md` when an issue creates or changes MAS file
structure or authoring expectations. Also name the concrete MAS spec being
filled or validated, such as `wiki/src/rtl/MAS/MAS_rv_cpu.md`.
