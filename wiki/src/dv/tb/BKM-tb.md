# Testbench Best Known Methodology

## TLDR

This page defines the lightweight UVM-style testbench methodology without requiring UVM.

Use this page when building or reviewing the lightweight UVM-style testbench. The main thing to notice is the responsibility boundary between stimulus, passive observation, prediction, comparison, checking, configuration, and debug output.

Purpose: define the lightweight UVM-style testbench methodology without requiring UVM.

## Philosophy

The FROG testbench should use UVM ideas without importing the UVM package. The
benefit is structure: tests, sequences, drivers, monitors, scoreboards,
reference models, checkers, coverage, and configuration have separate jobs.
The cost of a full framework is avoided.

This file describes what each component owns and why it exists. Add separate TB
component specs only when an implementation issue has real interfaces, fields,
or artifacts to document.

## Component Model

| Component | Expected Contract |
| --- | --- |
| `env` | Instantiates and connects the TB components and owns end-of-test policy. |
| `agent` | Groups active/passive protocol pieces and hides repetitive connection logic. |
| `bfm` | Provides task-level cycle/protocol access to DUT interfaces. |
| `driver` | Converts test intent into legal interface activity through the BFM. |
| `monitor` | Observes interface or retire behavior without driving the DUT. |
| `scoreboard` | Compares expected and observed results and reports mismatches clearly. |
| `reference-model` | Predicts architectural RV32I behavior at the right abstraction level. |
| `retirement-tracker` | Defines the architectural comparison point for committed instructions. |
| `coverage` | Records what behavior was exercised without becoming the pass/fail source. |

## Committed Instruction Comparison

CPU-level checking should compare architectural behavior at retirement, not
every internal pipeline signal. Internal signals may be checked by assertions or
targeted component tests, but the reference model and scoreboard should agree
on retired instructions, visible architectural state, memory/MMIO effects, and
exceptions or halts once those features exist.

For the CPU, "retired" means committed: the instruction completed, was not
speculative anymore, and was not killed by a branch flush, trap redirect, reset,
debug hold, or pipeline squash. The RTL retirement tracker must publish exactly
that committed stream. The reference model should execute the matching
instruction stream and expose the same architectural effects. The scoreboard
then compares expected and actual committed events in order.

This commit-stream approach is the CPU-specific DV architecture. The UVM-like
component structure is still useful for organization, but CPU correctness
confidence comes from the strong RV32I reference model plus committed
instruction comparison.

## Test Ownership

Focused tests select scenarios and expected intent. The TB owns observation,
prediction, comparison, reporting, and common protocol interaction. Regression
levels select which tests run at level0, level1, and level2; tests should not
hard-code regression policy.

## Configuration And Traceability

| Rule | Expected Behavior |
| --- | --- |
| Configuration is explicit | TB configuration selects active agents, interfaces, and comparison modes without hiding policy in tests. |
| Trace and logging are actionable | Monitors and trace specs should help isolate expected vs actual mismatches quickly. |
| Sequences stay separate from tests | Sequences express reusable stimulus; tests select scenarios and pass/fail intent. |
| Coverage supports review, not pass/fail | Coverage records exercised behavior; scoreboards and checkers decide correctness. |
| Interfaces are typed | Monitors and BFMs should publish structured transactions rather than loose signal bundles. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/dv/tb/BKM-tb.md` | This file: lightweight UVM-style TB methodology. |
| `wiki/src/dv/verification_plan.md` | Verification strategy, test classes, regression closure, and CPU comparison path. |

## How Issues Should Reference This BKM

Name `wiki/src/dv/tb/BKM-tb.md` when an issue creates or changes TB component
roles, committed-instruction comparison, or trace/debug contracts. Point to a
separate component spec only after one exists with concrete implementation
details.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Monolithic testbench file | Makes roles, reuse, and failure isolation unclear. |
| Scoreboard fed by raw wires only | Produces brittle, unreadable comparison logic. |
| Tests that embed regression policy | Forces duplication when level0/level1/level2 selection changes. |
| Cycle-by-cycle CPU scoreboarding | Over-constrains microarchitecture and fights legitimate pipeline changes. |

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Does each TB component have one clear role? | Yes. |
| Is stimulus separated from passive observation? | Yes. |
| Is the scoreboard error actionable? | Yes, it identifies expected and actual behavior. |
| Is the reference-model comparison point documented? | Yes, especially for CPU committed instructions. |
| Can tests be composed into regression levels? | Yes. |
