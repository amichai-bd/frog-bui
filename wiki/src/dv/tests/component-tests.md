# Component DV Tests

Purpose: scaffold standalone DV test intent for individual RTL blocks and reusable subsystems.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Component inventory | UART, VGA, PS2 keyboard, memories, CPU-facing peripherals, common protocol adapters, and other standalone units. |
| Testbench ownership | Which lightweight UVM-style TB components are needed for each standalone block. |
| Protocol focus | What protocol, timing, reset, and error behavior each component test should verify. |
| Reuse path | How component tests reuse agents, BFM, monitors, scoreboards, and checkers. |
| Promotion policy | Which component tests belong in level0, level1, and level2 regressions. |
| Boundary to platform tests | Component tests verify a block alone; platform tests verify CPU-driven system integration. |
