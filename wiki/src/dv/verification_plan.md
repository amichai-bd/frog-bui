# Verification Plan

## TLDR

This page is about Verification Plan. This page define the project verification strategy and closure evidence.

Use this page when planning verification strategy or confidence closure. The main thing to notice is the committed-instruction comparison model for CPU work and the clear split between drivers, monitors, scoreboards, reference models, checkers, coverage, and regressions.


Purpose: define the project verification strategy and closure evidence.

## Strategy

FROG verification uses focused tests plus a lightweight UVM-style testbench.
The main CPU confidence path is architectural comparison at instruction
commit, not cycle-by-cycle matching of private pipeline signals.

## Test Classes

| Class | Purpose |
| --- | --- |
| Component | Verify UART, PS2, memories, VGA-facing blocks, and reusable protocol pieces in isolation. |
| CPU | Verify RV32I behavior, hazards, branches, traps, loads/stores, and register writeback through committed events. |
| SoC integration | Run CPU software images against memory, MMIO, UART, VGA, input, and board-facing behavior. |
| Negative | Exercise illegal instructions, malformed packets, protocol errors, and timeout paths. |

## CPU Verification Backbone

1. RTL publishes only instructions that actually commit.
2. Killed, speculative, flushed, reset, or debug-held instructions stay out of
   the committed stream.
3. The RV32I reference model executes the same committed instruction stream.
4. The scoreboard compares PC, instruction, register writeback, memory/MMIO
   effects, trap/exception state, and end-of-test state.

Assertions and component tests may check internal protocol details. CPU
architectural pass/fail should converge on the committed-instruction reference
path whenever model support exists.

## Regression Closure

| Level | Use |
| --- | --- |
| `level0` | Fast compile/reset/smoke checks for normal iteration. |
| `level1` | Broader directed and integration tests for PR confidence. |
| `level2` | Longer milestone checks and wider integration confidence. |

Every regression report should name the selected level, command, result,
failing test, and artifact or log path needed for debug.
