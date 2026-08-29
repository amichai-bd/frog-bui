---
name: dv-testbench-coder
description: >-
  Build FROG verification environments, testbench components, and regression.
  Use when an issue touches src/dv/, the DV plan, testbench specs, or
  regression policy.
---

# DV And Testbench Coder

## When To Use

- An issue creates or extends verification under `src/dv/rv_cpu/`,
  `src/dv/uart_ctrl/`, or `src/dv/ps2_keyboard/`.
- Testbench components (env, agent, driver, monitor, scoreboard, reference
  model, coverage) or sequences/tests change.
- Regression levels, selection, or reporting policy change.

## Governing BKMs And Specs

Read before editing covered paths:

- `wiki/src/dv/BKM-dv.md` — DV philosophy, reference-model/scoreboard strategy,
  and confidence expectations.
- `wiki/src/dv/tb/BKM-tb.md` — testbench component contract and structure.
- `wiki/src/dv/verification_plan.md` and `wiki/src/dv/tests/` — plan, taxonomy,
  and test definitions.
- `wiki/src/dv/regression/` — regression levels, selection policy, and
  reporting.
- `wiki/src/rtl/BKM-RTL.md` — the single authoritative RTL naming convention
  and committed retire/trace contract that DV consumes.

## Rules

1. Compare CPU correctness through the committed retire/trace event stream, not
   private forwarding, stall, or bubble timing.
2. Keep testbench components aligned with the `wiki/src/dv/tb/` specs; update the
   spec when a component contract changes.
3. Map new tests to the taxonomy in `wiki/src/dv/tests/` and to a regression
   level in `wiki/src/dv/regression/`.
4. Make checker and scoreboard failures point to the offending event and
   expected-vs-actual values.
5. Spell public RTL ports, package fields, and trace identifiers exactly as
   defined by the owning HAS/MAS and `wiki/src/rtl/BKM-RTL.md`. Do not introduce
   a separate DV naming convention for RTL signals.
6. Keep the non-UVM CPU TB structure in `src/dv/rv_cpu/tb/`: `rv_cpu_env`
   composes, `rv_cpu_agent` groups protocol pieces, `rv_cpu_bfm` owns signal
   tasks, `rv_cpu_driver` translates intent, and `rv_cpu_monitor` observes.
7. Route CPU architectural events through `rv_cpu_retirement_tracker`; only
   completed events qualified by `retire_valid_Q104H` reach the scoreboard and
   reference-model hook.
8. Validate structure with `python tools/build/frog_builder.py -dv_compile`;
   use `-dv_compile -simulator` for compilation and `-rv32i_smoke` for the
   structured level0 simulation when ModelSim/Questa is available.
9. Keep `rv_cpu_reference_model_hook` independent of DUT-private state: load
   its program image, step its own PC/register/memory state once per tracker
   event, and let `rv_cpu_scoreboard` compare every available `t_retire` field.
10. When extending the implemented ISA subset, update model decode coverage and
    the reference-model/scoreboard specs in the same issue. Unsupported retired
    instructions must fail with the commit index, PC, and instruction value.
11. Validate complete legal RV32I encodings, including R-type `funct7`,
    shift-immediate upper bits, and JALR `funct3`; M-extension and reserved
    encodings are unsupported and must not mutate model architectural state.
12. Keep reference-model decode independent: derive a DV-owned architectural
    instruction kind from raw instruction bits before executing model behavior;
    shared ISA constants may be reused, but DUT decoder outputs may not.
13. Register CPU tests in `cfg/ci/dv_regressions.json` with stable labels,
    runner and timeout requirements, and required log markers. Keep level0 fast;
    make level1 a strict superset through manifest inclusion. Treat overall
    runtime budgets and runner names as policy metadata; the builder enforces
    per-test timeouts and required markers.
14. UART host/control verification uses typed `t_uart_ctrl_cmd` observations: the
    monitor is passive, the checker compares every public packet field and
    status, and negative cases distinguish malformed, CRC, unsupported, and
    unknown-command diagnostics. Run the builder-owned `-uart_host_smoke`.
15. VGA verification must cross the complete public boundary: host-port
    text/font reads and writes, at least one set and clear glyph pixel, sync
    timing/polarity, blanked RGB, and CPU-domain status after CDC settling.
    Register it under the stable `vga-display-smoke` level0 label.
16. PS2 verification drives serialized start/data/parity/stop frames across the
    synchronized pin boundary and observes the FIFO through MMIO. Check good
    ordering/pop, simultaneous full-FIFO pop/receive, held requests, malformed
    entries, independent clears, disable boundaries, and complete overflow
    draining through builder `-ps2_smoke` and stable level0 label
    `ps2-keyboard-smoke`.
17. SoC software tests load all four binaries from one generated manifest,
    poison memories before loading, compare every supported retire through the
    independent model, and terminate on a declared signature write before
    checking public side effects. Dry-run and contract-only selectors must not
    report executed simulation.
    Contract-only actions use a stable `contract-pass`/`validated` state and
    remain outside regression executed/passed counts.
18. Regression failures must preserve the per-test log and stable JSON/Markdown
    summary, identify the label, selector/software image, seed/config when
    applicable, exact command and reason, and name the configuration-owned next
    debug surface. Read the summary and log before rerunning a failing label.
19. Centralize SoC image memory hierarchy in one documented adapter. Selector
    tops must express signature, timeout, inputs, and public oracles without
    arbitrary deep writes. Executable VGA evidence includes storage plus timed
    foreground/background/blank pixels, sync widths, and settled CPU status;
    executable console evidence injects serialized PS2 pins and checks
    malformed-entry recovery plus rendered/final public state.

## Conflict Handling

If this skill, the DV/testbench BKMs, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the named simulation or regression target and record command and result,
  or document the exact blocker if the simulator is unavailable.
- Do not commit simulator logs, coverage databases, or waveform output.
- Run `python tools/build/frog_builder.py -regression -level level0` for the
  fast CPU gate and level1 for broader review confidence when the change crosses
  CPU integration boundaries.


## Canonical Memory-Map Rule

DV consumes generated `rv_pkg` constants or canonical manifest metadata and
must not create literal architecture maps. Run the positive/negative
`tools.build.test_memory_map` fixtures and reject stale-consumer false PASS
before simulation or regression claims.
