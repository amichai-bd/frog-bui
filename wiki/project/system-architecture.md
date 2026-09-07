# System Architecture Specification

This page describes the FROG system at the level shared by RTL, DV, software,
FPGA, and tools.

Use this page to understand the project-wide contract before diving into a discipline-specific file. Focus on how it keeps structure, goals, source ownership, and generated-output policy aligned across the rebuild.



## System Shape

FROG is a compact RV32I platform with:

- CPU RTL under `src/rtl/rv_cpu/`.
- Memory and MMIO contracts shared through RTL packages and configuration.
- UART host/control, PS2/input, VGA/display, and board-visible FPGA I/O.
- Freestanding software images built into memory artifacts.
- DV environments that compare committed CPU behavior against a reference model.
- Builder-owned flows for simulation, software images, FPGA work, statistics,
  and generated wiki publication.

## Source Of Truth

| Contract | Owner |
| --- | --- |
| Repository paths | `wiki/project/root-layout.md` |
| Memory map | `cfg/memory_map.yaml` under schema `frog.memory_map.v1`; `wiki/cfg/memory-map.md` defines generation and consumer policy |
| RTL package, macro, and module ownership | `wiki/src/rtl/HAS.md`, `wiki/src/rtl/BKM-RTL.md`, `wiki/src/rtl/MAS/` |
| Verification strategy | `wiki/src/dv/BKM-dv.md`, `wiki/src/dv/verification_plan.md` |
| Software platform expectations | `wiki/src/sw/BKM-sw.md` |
| FPGA and board flow expectations | `wiki/src/fpga/BKM-fpga.md` |
| Tool and CI behavior | `wiki/tools/BKM-tools.md`, `wiki/devops/` |

## Memory Map

Do not duplicate region bases or sizes across specs. Change the canonical YAML,
run `-memory_map_generate`, and require `-memory_map_check`. The table below is
an explanatory snapshot; the YAML and its generated consumers remain enforceable.

| Region | Base | Size | Owner / notes |
| --- | --- | --- | --- |
| IMEM | `0x0000_0000` | `0x0001_0000` | Instruction fetch and debug/image load. Fetch read is combinational. |
| DMEM | `0x1000_0000` | `0x0001_0000` | CPU load/store data memory and debug load. |
| MMIO aperture | `0x2000_0000` | `0x0001_0000` | Platform control/status registers (`rv_mmio`). |
| UART application-input window | `0x2000_0000` | `0x0000_0100` | CPU-visible input FIFO registers at offsets `0x00`-`0x0c`; host/control and application input share one packet transport. |
| VGA text | `0x2000_1000` | `0x0000_1000` | 80x30 byte-per-cell character storage; CPU/host writable and VGA readable. |
| VGA font | `0x2000_2000` | `0x0000_1000` | 256 glyphs x 16 rows x one byte; CPU/host writable and VGA readable. |

Routing rules:

- CPU load/store and halted host/image-load traffic share one shaping path
  through `rv_ls` inside `rv_memory_subsystem`.
- VGA text/font windows sit inside the MMIO aperture numerically and must be
  matched before the remaining aperture becomes MMIO register space.
- VGA scanout uses an independent 25 MHz clock, 640x480 visible timing, 8x16
  glyphs, and one global foreground/background IRGB color pair. The complete
  display contract is `wiki/src/rtl/MAS/MAS_vga.md`.
- PS2 input synchronizes the external pins, decodes receive-only 11-bit frames,
  and queues eight scan-code/error entries for pop-on-read MMIO access. The
  complete input contract is `wiki/src/rtl/MAS/MAS_ps2.md`.
- [DE10-Lite joystick input](../src/fpga/de10_lite/joystick.md) supplies raw
  ADC X/Y and a synchronized, debounced button through read-only board MMIO.
  The [software input API](../src/sw/platform-stack/platform-libraries.md#directional-input-joystick-and-keyboard)
  decodes direction and combines keyboard/joystick requests; game rules remain
  in applications.
- Software observes the map through the generated `src/sw/include/frog/memory_map.h`; the generated linker `MEMORY` block uses the same model.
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
CPU, memory map, MMIO records, unified packet UART endpoint, application-input
FIFO, PS/2 receiver, and VGA
records proven in simulation. It does not define an FPGA-only architecture.

The board derives one 25 MHz SoC clock from its 50 MHz reference. CPU/platform,
UART host/control, PS/2, and VGA all use that clock, avoiding board-level functional
clock crossings among those consumers. A separate 10 MHz PLL drives the ADC
conversion clock; the vendor core returns tagged results in the 25 MHz domain.
This adds one ADC block and one PLL; the SoC clock remains divide-by-two.
Reset asserts from active-low `KEY[0]` and releases
synchronously after the generated clock locks.
Quartus execution and every generated database/report/bitstream remain
builder-owned; the joystick guide links the build and physical acceptance evidence.


## Enforceable Memory-Map Boundary

The parser, schema, generated boundaries, validation failures, versioning, and
Issue #33 reload handoff are specified in `wiki/cfg/memory-map.md`. The checked-in
RTL/C/linker outputs are consumers, not co-equal architecture owners. Behavior
outside the declared YAML keys stays in its HAS/MAS/software/FPGA owner.
