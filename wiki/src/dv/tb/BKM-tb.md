# Testbench Best Known Methodology

Purpose: define the lightweight UVM-style testbench methodology without requiring UVM.

## Philosophy

The FROG testbench should use UVM ideas without importing the UVM package. The
benefit is structure: tests, sequences, drivers, monitors, scoreboards,
reference models, checkers, coverage, and configuration have separate jobs.
The cost of a full framework is avoided.

The TB specs describe what each component owns and why it exists. They should
not lock in private implementation details too early.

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

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Does each TB component have one clear role? | Yes. |
| Is stimulus separated from passive observation? | Yes. |
| Is the scoreboard error actionable? | Yes, it identifies expected and actual behavior. |
| Is the reference-model comparison point documented? | Yes, especially for CPU committed instructions. |
| Can tests be composed into regression levels? | Yes. |
