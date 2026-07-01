# Module Architecture Specification: rv_cpu

Purpose: define the CPU integration boundary.

## Scope

`rv_cpu` owns CPU top-level integration: package-visible CPU interfaces,
pipeline module composition, memory/MMIO connection, CSR/control connection,
and the committed-instruction stream consumed by DV.

## Retire Contract

The filled implementation must define:

| Item | Contract |
| --- | --- |
| Retire source | Which stage or submodule emits `retire_valid` and the retire record. |
| Commit qualification | Branch flush, trap redirect, reset, debug hold, and pipeline squash must suppress speculative retire events. |
| Event fields | PC, instruction, register writeback, memory/MMIO effect, trap/exception state, and pass/fail status when implemented. |
| DV consumer | TB retirement tracker, RV32I reference model, and scoreboard consume the event in order. |

## Status

Skeleton. Fill concrete ports, state, submodules, assertions, and validation in
the RTL implementation issue.
