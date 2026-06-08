# SoC Integration DV Tests

Purpose: scaffold integrated platform-level DV test intent where the CPU, software image, memories, MMIO, UART, VGA, input, and FPGA-facing behavior interact.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| CPU-driven MMIO tests | Software running on the CPU touches switches, keys, LEDs, seven-segment, control registers, and byte lanes. |
| CPU-driven UART tests | Software or debug flows exercise UART/control behavior through the integrated system. |
| CPU-driven VGA tests | Software writes text, font, graphics, image data, and visible display state through the integrated system. |
| CPU-driven input tests | Keyboard, PS2, console input, and interactive behavior observed through CPU/platform flow. |
| Multi-feature integration | How multiple platform features are combined in one scenario. |
| Boundary to component tests | Standalone UART, VGA, PS2, memory, or other block tests belong in `component-tests.md`. |

## CPU-Driven Check Rule

Software-image integration tests may use pass/fail signatures, memory dumps, or
platform-visible side effects, but CPU architectural correctness should still
come from committed-instruction comparison when the reference model supports the
tested feature. End-state signatures are useful evidence; they should not
replace the RTL commit stream plus RV32I reference-model scoreboard for CPU
behavior.
