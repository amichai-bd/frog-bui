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
| Memory map | `cfg/memory_map.yaml` (seed); this page names the contract; `rv_pkg.sv` and `src/sw/include/frog/memory_map.h` are consumers |
| RTL package, macro, and module ownership | `wiki/src/rtl/HAS.md`, `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/` |
| Verification strategy | `wiki/src/dv/BKM-dv.md`, `wiki/src/dv/verification_plan.md` |
| Software platform expectations | `wiki/src/sw/BKM-sw.md` |
| FPGA and board flow expectations | `wiki/src/fpga/BKM-fpga.md` |
| Tool and CI behavior | `wiki/tools/BKM-tools.md`, `wiki/devops/` |

## Memory Map

Do not duplicate region bases or sizes across specs. Change
`cfg/memory_map.yaml`, mirror it in `rv_pkg.sv` / `memory_map.h`, and point
other documents here.

| Region | Base | Size | Owner / notes |
| --- | --- | --- | --- |
| IMEM | `0x0000_0000` | `0x0001_0000` | Instruction fetch and debug/image load. Fetch read is combinational. |
| DMEM | `0x1000_0000` | `0x0001_0000` | CPU load/store data memory and debug load. |
| MMIO aperture | `0x2000_0000` | `0x0001_0000` | Platform control/status registers (`rv_mmio`). |
| UART debug window | `0x2000_0000` | `0x0000_0100` | Sub-window of MMIO; stubbed until UART/debug issues #22-#23. |
| VGA text | `0x2000_1000` | `0x0000_1000` | 80x30 byte-per-cell character storage; CPU/debug writable and VGA readable. |
| VGA font | `0x2000_2000` | `0x0000_1000` | 256 glyphs x 16 rows x one byte; CPU/debug writable and VGA readable. |

Routing rules:

- CPU load/store and halted debug/image-load traffic share one shaping path
  through `rv_ls` inside `rv_memory_subsystem`.
- VGA text/font windows sit inside the MMIO aperture numerically and must be
  matched before the remaining aperture becomes MMIO register space.
- VGA scanout uses an independent 25 MHz clock, 640x480 visible timing, 8x16
  glyphs, and one global foreground/background IRGB color pair. The complete
  display contract is `wiki/src/rtl/MAS/MAS_vga.md`.
- PS2 input synchronizes the external pins, decodes receive-only 11-bit frames,
  and queues eight scan-code/error entries for pop-on-read MMIO access. The
  complete input contract is `wiki/src/rtl/MAS/MAS_ps2.md`.
- Software observes the map through `src/sw/include/frog/memory_map.h`.
- The board-register table is owned by `cfg/memory_map.yaml` and detailed in
  `wiki/src/rtl/MAS/MAS_memory_subsystem.md`; software uses
  `src/sw/include/frog/mmio.h` rather than spelling volatile addresses locally.
- DV observes memory effects on the committed retire stream
  (`t_retire.mem_*`), not private pipeline timing.

## Architecture Rules

- Shared constants and types belong in checked-in configuration or RTL packages,
  not copied into leaf modules.
- Generated artifacts stay out of source control.
- Simulation is the normal debug loop; FPGA work validates board-specific
  behavior.
- Specs should capture interfaces and intent, not restate implementation line
  by line.

## DE10-Lite Realization

The physical realization boundary is `frog_cpu_de10_lite_top`. Checked-in RTL,
QPF/QSF/SDC, and `build.yaml` inputs live under
`src/fpga/rv_cpu/de10_lite/`; board IO, pins, clock/reset behavior, and safety
are specified under `wiki/src/fpga/de10_lite/`. The board top reuses the same
CPU, memory map, MMIO records, UART/debug protocol, PS/2 receiver, and VGA
records proven in simulation. It does not define an FPGA-only architecture.

The CPU/platform runs from 50 MHz and VGA scanout runs from 25 MHz. Reset
asserts from active-low `KEY[0]` and releases synchronously in each domain.
Quartus execution and every generated database/report/bitstream remain
builder-owned follow-up work.
