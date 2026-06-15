# FPGA Best Known Methodology

Purpose: define the FPGA philosophy, board flow, generated artifact handling, and safety rules expected by FROG workshop issues.

## Philosophy

FPGA work should be reproducible from checked-in RTL, constraints,
configuration, and software-image inputs. The board flow is not an escape hatch
around simulation or the Python builder. It is the hardware realization of the same project
contracts.

Simulation is the primary debug loop. FPGA builds are used when timing,
synthesis, board integration, VGA, UART, switches, keys, LEDs, seven-segment
displays, or real hardware visibility are the behavior under test.

## Builder-Owned FPGA Flow

| Flow Area | Expected Implementation Style |
| --- | --- |
| Synthesis | Analysis/synthesis targets should be declared in the Python builder flow and produce reproducible reports. |
| Full compile | Full Quartus compile should produce the expected SOF from the pin-assigned board project. |
| MIF reload | Software-only iteration should refresh memory images through the declared reload path. |
| Programming | Board programming should use repo-local builder or wrapper targets, not ad hoc vendor commands. |
| Statistics | Resource, timing, warning, and artifact statistics should be collected from declared outputs. |
| Artifacts | Generated projects, reports, SOF/POF files, databases, and refreshed MIFs stay in generated or ignored locations. |
| Human frontend | `frog-build-sim` may select FPGA synth/full/reload/program targets through friendly flags, but the selected work remains builder-owned. |

## Board Contracts

`de10_lite/` specs describe board-visible contracts: clocks, reset, pins,
programming expectations, and safety boundaries. These specs should not become
copies of vendor manuals. They should document the FROG-specific usage of the
board and the assumptions that RTL, software, tools, and CI rely on.

## Required Patterns

| Pattern | Requirement |
| --- | --- |
| Build before program | Program only SOF outputs produced by the matching declared FPGA target. |
| Pin assignments are source | Board pin and project constraints are checked-in inputs, not generated state. |
| Generated state is disposable | Quartus databases, reports, output files, and local project caches are not source of truth. |
| Software image is explicit | FPGA builds state which RISC-V software image is embedded or reloaded. |
| Hardware limits are documented | Timing, resource, board I/O, and clock/reset assumptions belong in specs or reports. |

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Programming ad hoc `output_files/` artifacts | The artifact may not match the intended board project or software image. |
| Debugging RTL first with full FPGA compiles | It slows feedback and hides bugs that simulation can isolate. |
| Committing Quartus generated output | It creates stale binary/report noise and weakens reproducibility. |
| Calling vendor tools directly in normal flow | It bypasses repo-local configuration and makes agent behavior inconsistent. |
| Exposing standalone Quartus tool families | It splits ownership from the builder and makes synthesis/program/stats behavior drift. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/fpga/BKM-fpga.md` | This file: FPGA philosophy, safety, and builder-owned flow policy. |
| `wiki/src/fpga/de10_lite/board.md` | Board project and FROG-specific usage contract. |
| `wiki/src/fpga/de10_lite/pins.md` | Pin assignments and board I/O contract. |
| `wiki/src/fpga/de10_lite/clocks-and-reset.md` | Clock and reset assumptions. |
| `wiki/src/fpga/de10_lite/programming.md` | Safe programming expectations and boundaries. |
| `wiki/src/fpga/quartus/synthesis.md` | Synthesis target contract. |
| `wiki/src/fpga/quartus/full-compile.md` | Full compile and SOF production contract. |
| `wiki/src/fpga/quartus/mif-reload.md` | Software-image reload contract. |
| `wiki/src/fpga/quartus/reports-and-artifacts.md` | Reports, statistics, and generated artifact policy. |
| `src/fpga/rv_cpu/de10_lite/` | DE10-Lite board project sources. |
| `tools/fpga/` | Builder-owned FPGA wrapper helpers. |

Generated MIF/SOF/report safety, builder-owned Quartus flows, and explicit
software-image selection are part of this BKM.

## First Validation Issues

| Area | Issue | Expected Outcome |
| --- | --- | --- |
| DE10-Lite board project and pin contracts | 31 | Board project, pins, clocks, and reset validated. |
| Quartus synthesis and full compile targets | 32 | Builder-owned synth/full compile path validated. |
| MIF reload and software image selector | 33 | Software-only FPGA iteration path validated. |
| Safe FPGA programming wrapper | 34 | Programming wrapper and artifact checks validated. |
| FPGA demo validation | 47 | Board-visible behavior validated on hardware. |

## How Issues Should Reference This BKM

Name `wiki/src/fpga/BKM-fpga.md` for board, Quartus, programming, or artifact
policy issues. Also name the concrete FPGA spec being filled, such as
`wiki/src/fpga/de10_lite/programming.md` or
`wiki/src/fpga/quartus/mif-reload.md`.

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Is the FPGA behavior tied to a builder target or wrapper? | Yes. |
| Are generated artifacts kept out of source control? | Yes. |
| Is the selected software image explicit? | Yes, when the FPGA target embeds or reloads software. |
| Is simulation used first where practical? | Yes, unless the issue is board-specific. |
| Are board safety and programming assumptions documented? | Yes, under the FPGA specs. |
