# FPGA

This page defines the FPGA philosophy, board flow, generated artifact handling, and safety rules expected by FROG workshop issues.

Use this page when deciding how FPGA work should be built, validated, or handed off. Focus on the boundary between reproducible checked-in inputs and disposable generated Quartus or board artifacts.

If you are choosing a command rather than defining flow policy, start with the
[beginner FPGA command guide](README.md). It gives copy/paste full-compile,
reload, programming, software-image, UART, and dry-run workflows.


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
| Human frontend | `frog-build -ip frog_cpu -fpga ...` may select FPGA synth/full/reload/program targets through friendly flags, but the selected work remains builder-owned. |

Synthesis, full compile, MIF reload, programming, and board/UART validation
require Quartus, board access, or other licensed/local environments, so every
one of these flows runs on `runner:self-hosted`. The runner class and gating
level for each rung are defined in the runner responsibility matrix in
`wiki/devops/gh-ci-and-runner.md`. Hosted GitHub runners never own these
flows, and Pages or statistics publication must not depend on them.

Implemented synthesis, full-compile, MIF-reload, and safe-program commands are:

| Flow | Friendly command | Direct builder action | Required executable |
| --- | --- | --- | --- |
| Analysis/synthesis | `frog-build -ip frog_cpu -fpga synth -selector <selector>` | `python tools/build/frog_builder.py -quartus_synth -selector <selector>` | `quartus_map` |
| Full compile | `frog-build -ip frog_cpu -fpga full -selector <selector>` | `python tools/build/frog_builder.py -quartus_full_compile -selector <selector>` | `quartus_sh` |
| MIF reload | `frog-build -ip frog_cpu -fpga reload -selector <selector>` | `python tools/build/frog_builder.py -mif_reload -selector <selector>` | `quartus_cdb`, `quartus_asm` |
| Safe program | `frog-build -ip frog_cpu -fpga program -selector <selector>` | `python tools/build/frog_builder.py -safe_program -selector <selector>` | `quartus_pgm` plus one unambiguous USB-Blaster |

The friendly `-selector` spelling makes the software-image role explicit.
Existing commands using `-test <selector>` remain backward-compatible aliases.

Add `-dry_run` to validate the checked-in project, software-image selector,
generated layout, expected reports/SOF, and command without requiring Quartus or
writing output. Real execution materializes below
`workdir/fpga/rv_cpu/de10_lite/<selector>/<flow>/` and emits the normalized
contract in `wiki/src/fpga/quartus/{synthesis,full-compile,mif-reload,artifacts}.md`
or `wiki/src/fpga/de10_lite/programming.md`.
Hosted CI may validate the dry-run contract but cannot claim the licensed flow
ran.

## Board Contracts

Board-visible contracts include clocks, reset, pins, programming expectations,
and safety boundaries. The implemented DE10-Lite details live in `board.md`,
`pins.md`, and `clocks-and-reset.md`; this BKM remains the policy owner. Do not
copy vendor manuals into the wiki.

## Required Patterns

| Pattern | Requirement |
| --- | --- |
| Build before program | `safe_program` consumes only the current successful target full-compile or target reload report, including its explicit authenticated fitted-base identity, and a SOF whose current SHA-256 matches all owning artifact evidence. |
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
| `wiki/src/fpga/de10_lite/board.md` | Board top, integration boundary, and checked-in/generated file contract. |
| `wiki/src/fpga/de10_lite/pins.md` | Physical pin allocation and GPIO electrical safety. |
| `wiki/src/fpga/de10_lite/clocks-and-reset.md` | 50/25 MHz domains, reset release, and CDC assumptions. |
| `wiki/src/fpga/de10_lite/vga-display.md` | 25 MHz VGA scanout and text/font image handoff to the later board project. |
| `wiki/src/fpga/de10_lite/programming.md` | Safe artifact selection, USB-Blaster discovery, JTAG PASS evidence, reports, and UART separation. |
| `wiki/src/fpga/quartus/synthesis.md` | Builder-owned analysis/synthesis command and evidence contract. |
| `wiki/src/fpga/quartus/full-compile.md` | Builder-owned full-compile, timing-report, and SOF contract. |
| `wiki/src/fpga/quartus/artifacts.md` | Generated materialization, report schema, naming, and retention contract. |
| `wiki/src/fpga/quartus/mif-reload.md` | Same-selector fitted-database refresh, false-PASS gates, and fresh-SOF handoff contract. |
| `src/fpga/rv_cpu/de10_lite/` | DE10-Lite board project sources. |
| `tools/fpga/` | Builder-owned FPGA wrapper helpers. |

Generated MIF/SOF/report safety, builder-owned Quartus flows, and explicit
software-image selection are part of this BKM.

## How Issues Should Reference This BKM

Name `wiki/src/fpga/BKM-fpga.md` for board, Quartus, programming, or artifact
policy issues. Create a concrete FPGA leaf spec only when the issue adds real
board, pin, timing, programming, or artifact details.

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Is the FPGA behavior tied to a builder target or wrapper? | Yes. |
| Are generated artifacts kept out of source control? | Yes. |
| Is the selected software image explicit? | Yes, when the FPGA target embeds or reloads software. |
| Is simulation used first where practical? | Yes, unless the issue is board-specific. |
| Are board safety and programming assumptions documented? | Yes, under the FPGA specs. |

## Issue #133 Memory-Inference Evidence

Before an Issue #133 change can claim FPGA closure, the implemented #32 builder-owned Quartus flow must retain a real synthesis report and identify RAM/resource mapping for IMEM, DMEM, VGA text, VGA font, and the register-file implementation. Source-level/static and ModelSim evidence are necessary but not a substitute. #133 invokes `-quartus_synth` and `-quartus_full_compile` through that builder only; missing native Quartus tools are a self-hosted-runner limitation, never a passing substitute for map/fit/timing evidence.


## Canonical Memory-Map Handoff

FPGA board manifests validate required initialized memories and the VGA pixel
clock against `cfg/memory_map.yaml`. A generated software image is accepted only
when its canonical schema/hash/region metadata matches the current model.
Issue #33 reload imports `tools.build.memory_map` indirectly through the same
validated board/image contract and consumes the generated manifest. It proves
explicit selected-base full-compile compatibility, replaces all declared bound MIFs,
and records database/SOF evidence without adding addresses, another parser, or
a second source of truth.
