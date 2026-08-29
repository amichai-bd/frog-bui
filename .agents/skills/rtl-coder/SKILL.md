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
- `wiki/src/rtl/MAS/module-interface-ledger.md` — live module ownership,
  interface status, and follow-up map; read it before defining or renaming a
  module contract.

## Rules

1. Put shared ISA, memory-map, CSR constants, types, and functions in
   `src/rtl/rv_cpu/rv_pkg.sv`; do not duplicate encodings locally. Treat
   `cfg/memory_map.yaml` as canonical and its delimited package block as generated.
2. Implement ordinary sequential state with the macros in
   `src/rtl/common/macros.svh` instead of ad hoc `always_ff`; document any
   deliberate exception.
3. Treat `wiki/src/rtl/BKM-RTL.md` as the single authority for file, module,
   instance, signal, stage, state/next-state, formatting, and commenting rules.
   Do not duplicate or override that convention in a skill or module MAS.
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
9. MAS entries must explicitly name the stage timing they own, which ordinary
   flops use `macros.svh`, which assertion macros are expected, the state and
   next-state pairs governed by the BKM, and every direct `always_ff` exception.
10. `wiki/src/rtl/MAS/module-interface-ledger.md` is the live module ownership,
    implementation status, and follow-up issue map for the clean rebuild. Use it
    with the owning HAS/MAS for every module contract.
11. For the CPU datapath, keep `rv_if`, `rv_ctrl`, `rv_regfile`, `rv_dec`,
    `rv_exe`, `rv_wb`, and `rv_cpu` aligned as one observable flow: package-owned
    control records enter decode, register writeback returns through
    `t_wb2rf_req`, and committed observation leaves through `t_retire`.
12. `rv_ctrl` is the single CPU control module. It owns instruction
    classification *and* pipeline steering: the `_Q101H`-to-`_Q104H` control
    pipeline, branch redirect, flush, stall, debug hold, and
    `retire_valid_Q104H`. Do not add a second control module or re-derive any of
    those terms in `rv_cpu` or a datapath module.
13. Datapath modules take their stage advance enable from control
    (`t_if_ctrl.ready_Q100H`/`ready_Q101H`, `rv_dec`'s `ready_Q101H`,
    `t_exe_ctrl.ready_Q102H`, `t_ma_ctrl.ready_Q103H`,
    `t_wb_ctrl.ready_Q104H`) and gate their payload flops with `DFF_RST_EN`.
14. Read-after-write coverage is split by producer distance and must stay
    complete: `rv_exe` forwards from `_Q103H` and `_Q104H`, and `rv_regfile`
    bypasses the `_Q104H` write into the same-cycle `_Q102H` read. When a new
    result source is added, forward it from the *final* selected writeback value,
    not from an intermediate stage result.
15. Qualify an assertion whose property is only meaningful for some instruction
    classes. ModelSim ASE compiles but does not evaluate `FROG_ASSERT*`, so a
    passing local run is not assertion evidence; mirror the invariant in the
    directed testbench when it matters.
16. The decode-produced control record is `t_dec_ctrl`, and its instances are
    `dec_ctrl_Q101H` through `dec_ctrl_Q104H`. Keep the `dec_ctrl_` prefix on the
    staged copies; the name marks where the record is produced, not which stage
    reads it.
17. Comment density follows `wiki/src/rtl/BKM-RTL.md` "Commenting And Section
    Headers": one short line labeling each mux, hazard term, operation decode,
    and stage boundary. One line is the target, two is the limit, and never
    restate the expression in prose.
18. Represent finite encoded fields with explicit, package-owned enums instead
    of collections of loose parameters. Keep subsystem behavior, encodings,
    and test commands in the owning HAS, MAS, and verification specs.
19. For software-visible MMIO, keep offsets and field masks aligned across
    `cfg/memory_map.yaml`, `rv_pkg.sv`, and the owning MAS. Specify reset,
    access, reserved-bit, partial-write, and unmapped-address behavior.
20. UART host/control modules consume `uart_ctrl_pkg` for SOF/version/opcode/status,
    CRC, packet, MMIO, and debug records. Keep packet fields and command/error
    behavior aligned with `wiki/src/rtl/MAS/MAS_uart.md`; CPU memory/reset
    translation belongs in `rv_uart_host_ctrl`, not the serial parser.
21. VGA RTL keeps CPU/host access on `clk` and scanout on `clk_25MHz`. Use the
    dual-clock RAM and synchronizer exceptions documented in `MAS_vga.md`,
    align synchronous text/font reads with raster timing, apply global color
    only at a frame boundary, and synchronize level status into MMIO.
22. PS2 input uses two-flop pin synchronizers and falling-edge frame sampling.
    Keep `t_ps2_fifo_entry`, typed MMIO status/pulses, the eight-entry FIFO,
    pop-on-accepted-read behavior, and software-visible masks aligned with
    `MAS_ps2.md`. Held MMIO requests have no control side effects, simultaneous
    pop/receive keeps the FIFO count stable, and a completed event survives a
    same-boundary disable.
23. A load-use replay may outlive an unrelated Q104H producer. Preserve the
    consumer's resolved operand fallbacks in `rv_exe`, keep live Q103H/Q104H
    forwarding higher priority, and consume the control-owned
    `load_use_stall_Q102H` term instead of re-deriving the hazard in datapath.
24. FPGA-facing wrappers use `MAS_fpga_wrappers.md`: keep board IO as scalar
    physical pins at the top, reuse typed platform records internally, release
    reset independently in each clock domain, and document direct `always_ff`
    exceptions for reset synchronization and clock generation.

## Conflict Handling

If this skill, `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/BKM-MAS.md`, and the
issue disagree, update them together in the same PR or record the conflict as a
blocker on the issue.

## Validation Notes

- Run `python tools/build/frog_builder.py -rtl_compile` for bootstrap package,
  macro, and CPU datapath source-contract checks; use `-simulator` when ModelSim
  is available.
- Run the narrowest builder-owned simulation or regression that exercises the
  changed behavior, as named by the owning verification spec.
- Run `python tools/build/frog_builder.py -vga_smoke` for VGA text/font,
  graphics, timing, or status changes.
- Run `python tools/build/frog_builder.py -ps2_smoke` for PS2 receiver, FIFO,
  MMIO data/status/control, or input-error changes.
- Update the HAS/MAS spec in the same PR as the RTL change.
- Do not commit simulator logs, waveform databases, or other generated output.


## Canonical Memory-Map Rule

`cfg/memory_map.yaml` is canonical. The delimited memory-map block in
`rv_pkg.sv` is generated; never edit it by hand or duplicate its address,
MMIO, PS/2, or VGA constants. Run `-memory_map_generate` after an approved YAML
change and require `-memory_map_check` plus RTL validation.
