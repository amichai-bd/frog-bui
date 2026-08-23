# Source

This section documents the implementation and verification contracts for the
FROG RV32I platform across RTL, DV, software, and FPGA integration.

Use the discipline BKMs for working conventions, then follow their linked
architecture and component specifications for concrete behavior. Source files
under `src/` implement these contracts; this wiki section does not mirror them
line by line.

## Disciplines

| Area | Responsibility | Start Here |
| --- | --- | --- |
| RTL | CPU, memory, MMIO, peripheral, and shared hardware architecture and module contracts. | [RTL BKM](rtl/BKM-RTL.md) and [RTL HAS](rtl/HAS.md) |
| DV | Verification strategy, lightweight testbench structure, reference-model comparison, and regressions. | [DV BKM](dv/BKM-dv.md) and [Verification Plan](dv/verification_plan.md) |
| Software | Startup, linker, runtime, public platform APIs, software images, and programs. | [Software BKM](sw/BKM-sw.md) and [Program Integration](sw/platform-stack/program-integration.md) |
| FPGA | Beginner commands, board integration, builder-owned synthesis/programming, and hardware-validation expectations. | [FPGA Commands: Start Here](fpga/README.md), [FPGA BKM](fpga/BKM-fpga.md), and [DE10-Lite Board](fpga/de10_lite/board.md) |

## How To Navigate

Start with the BKM for the discipline you plan to change. For RTL, continue to
the HAS and owning MAS before editing a module. For DV, identify the intended
test class and regression level. For software, follow the platform-stack and
program contracts. For FPGA work, use the board-specific specifications and
the builder-owned flow rather than standalone vendor commands.

Changes that cross disciplines should also be checked against the
[system architecture](../project/system-architecture.md) so shared interfaces
and artifacts remain aligned.
