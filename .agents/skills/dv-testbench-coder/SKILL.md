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

## Conflict Handling

If this skill, the DV/testbench BKMs, and the issue disagree, update them
together in the same PR or record the conflict as a blocker on the issue.

## Validation Notes

- Run the named simulation or regression target and record command and result,
  or document the exact blocker if the simulator is unavailable.
- Do not commit simulator logs, coverage databases, or waveform output.
