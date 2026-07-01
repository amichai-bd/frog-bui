# Module Architecture Specification: Memory Subsystem

Purpose: define grouped memory subsystem ownership.

The memory subsystem owns instruction memory, data memory, MMIO decode, VGA
memory windows, byte enables, alignment behavior, and software-image-visible
memory loading. VGA scanout/display behavior belongs to `MAS_vga.md`.

## Contracts To Fill

| Area | Contract |
| --- | --- |
| Address map | IMEM, DMEM, MMIO, UART/debug, VGA text/font/graphics, and reserved ranges. |
| Access behavior | Reads, writes, byte lanes, alignment, stalls, errors, and reset-visible state. |
| Image loading | How IMEM/DMEM/VGA/font artifacts connect to simulation and FPGA flows. |
| DV hooks | Memory tests, MMIO tests, software-driven checks, and scoreboard fields. |

## Status

Skeleton. Fill concrete interfaces and behavior in the memory implementation
issue.
