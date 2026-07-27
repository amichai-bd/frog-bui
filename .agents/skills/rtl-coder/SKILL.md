---
name: rtl-coder
description: >-
  Implement and review FROG SystemVerilog RTL. Use when an issue touches
  src/rtl/ packages, modules, macros, or the HAS/MAS RTL contracts.
---

# RTL Coder

## When To Use

- An issue creates or extends RTL under `src/rtl/common/`, `src/rtl/rv_cpu/`,
  `src/rtl/uart_ctrl/`, or `src/rtl/ps2_keyboard/`.
- A module interface, pipeline stage, package type, or flop/state contract
  changes.
- RTL behavior changes and the matching HAS/MAS spec must change with it.

## Governing BKMs And Specs

Read before editing covered paths:

- `wiki/src/rtl/BKM-RTL.md` — RTL philosophy, package ownership, sequential and
  assertion macros, and pipeline-stage naming.
- `wiki/src/rtl/MAS/BKM-MAS.md` — MAS authoring methodology and the required
  module sections every MAS must keep.
- `wiki/src/rtl/HAS.md` — high-level RTL architecture.
- `wiki/src/rtl/MAS/` — the module architecture spec for the module you touch.
- `wiki/src/rtl/reference/` — package, macro, and module-interface hints; read
  these before defining a new module contract.

## Rules

1. Put shared ISA, memory-map, CSR constants, types, and functions in
   `src/rtl/rv_cpu/rv_pkg.sv`; do not duplicate encodings locally. Treat
   `cfg/memory_map.yaml` as the checked-in address-map seed when package
   constants need to match platform regions.
2. Implement ordinary sequential state with the macros in
   `src/rtl/common/macros.svh` instead of ad hoc `always_ff`; document any
   deliberate exception.
3. Use the pipeline-stage suffixes (`_Q100H`..`_Q104H`) from the BKM; do not
   invent new timing suffixes. Name same-stage combinational next-state values
   `next_signal_name_QXXXH`; D-based signal forms such as `_DXXXH`, `_D`, and
   `_d` are prohibited. `D` remains only a formal input argument in shared DFF
   macro definitions.
4. Check protocol, range, X, onehot, and stability with the shared `FROG_ASSERT*`
   macros.
5. Preserve the committed retire/trace contract so DV does not depend on private
   pipeline timing.
6. Keep each module MAS aligned with the required sections defined in
   `wiki/src/rtl/MAS/BKM-MAS.md`.
7. Before adding or renaming an RTL module, update
   `wiki/src/rtl/MAS/module-interface-ledger.md` with the owning issue, owning
   MAS section, expected interface style, and the follow-up issue that completes
   deferred behavior.
8. Prefer typed package records for pipeline payloads, memory/MMIO/debug
   requests, retire traces, and FPGA-facing bundles. Loose scalar ports are
   acceptable for clocks, resets, primitive memories, external pins, and narrow
   control signals called out by the owning MAS.
9. MAS entries must explicitly name the stage suffixes they own
   (`_Q100H`..`_Q104H`), which ordinary flops use `macros.svh`, which assertion
   macros are expected, every same-stage `next_signal_name_QXXXH` value, and
   every direct `always_ff` exception.
10. `wiki/src/rtl/MAS/module-interface-ledger.md` is the live module ownership,
    implementation status, and follow-up issue map for the clean rebuild. Use it
    when historical reference hints are absent.
11. For the CPU datapath baseline, keep `rv_if`, `rv_ctrl_decode`, `rv_regfile`,
    `rv_dec`, `rv_exe`, and `rv_cpu` aligned as one observable flow: package-owned
    control records enter decode, register writeback returns through
    `t_wb2rf_req`, and committed observation leaves through `t_retire`.

## Conflict Handling

If this skill, `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/BKM-MAS.md`, and the
issue disagree, update them together in the same PR or record the conflict as a
blocker on the issue.

## Validation Notes

- Run `python tools/build/frog_builder.py -rtl_compile` for bootstrap package,
  macro, and CPU datapath source-contract checks; use simulator compile/lint once
  the self-hosted runner flow exists and record the command and result.
- Update the HAS/MAS spec in the same PR as the RTL change.
- Do not commit simulator logs, waveform databases, or other generated output.
