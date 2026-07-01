# System Architecture Specification

## TLDR

This page is about System Architecture Specification. This page describe the FROG system at the level shared by RTL, DV, SW, FPGA, and tools.

Use this page to understand the project-wide contract before diving into a discipline-specific file. The main thing to notice is how it keeps structure, goals, source ownership, and generated-output policy aligned across the rebuild.


Purpose: describe the FROG system at the level shared by RTL, DV, SW, FPGA, and
tools.

## System Shape

FROG is a compact RV32I platform with:

- CPU RTL under `src/rtl/rv_cpu/`.
- Memory and MMIO contracts shared through RTL packages and configuration.
- UART/debug, PS2/input, VGA/display, and board-visible FPGA I/O.
- Freestanding software images built into memory artifacts.
- DV environments that compare committed CPU behavior against a reference model.
- Builder-owned flows for simulation, software images, FPGA work, statistics,
  and generated wiki publication.

## Source Of Truth

| Contract | Owner |
| --- | --- |
| Repository paths | `wiki/project/root-layout.md` |
| RTL package, macro, and module ownership | `wiki/src/rtl/HAS.md`, `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/` |
| Verification strategy | `wiki/src/dv/BKM-dv.md`, `wiki/src/dv/verification_plan.md` |
| Software platform expectations | `wiki/src/sw/BKM-sw.md` |
| FPGA and board flow expectations | `wiki/src/fpga/BKM-fpga.md` |
| Tool and CI behavior | `wiki/tools/BKM-tools.md`, `wiki/devops/` |

## Architecture Rules

- Shared constants and types belong in checked-in configuration or RTL packages,
  not copied into leaf modules.
- Generated artifacts stay out of source control.
- Simulation is the normal debug loop; FPGA work validates board-specific
  behavior.
- Specs should capture interfaces and intent, not restate implementation line
  by line.
