# Module Architecture Specification: Memory Subsystem

Purpose: scaffold the grouped memory subsystem architecture contract for instruction memory, data memory, MMIO, VGA memory, and memory-mapped platform access.

## Table Of Contents To Fill

| Section | Placeholder Notes |
| --- | --- |
| Subsystem role | What memory-visible behavior is owned by the memory subsystem. |
| Module inventory | IMEM, DMEM, wrappers, MMIO, VGA memory windows, and platform memory-mapped blocks. |
| Address map | Instruction memory, data memory, MMIO, VGA text/font/graphics, UART/debug, and reserved ranges. |
| Access behavior | Reads, writes, byte enables, alignment, stalls, errors, and reset-visible state. |
| VGA relationship | How VGA text/font/graphics memory participates in the memory subsystem while the VGA subsystem owns scanout/display behavior. |
| Software image loading | How IMEM/DMEM/VGA/font image artifacts connect to simulation and FPGA flows. |
| Verification hooks | Memory tests, MMIO tests, VGA software-driven checks, scoreboards, and image-loader checks. |

## Placeholder Decisions

| Decision | Status | Notes |
| --- | --- | --- |
| TBD | Placeholder | Fill during the relevant workshop issue. |
