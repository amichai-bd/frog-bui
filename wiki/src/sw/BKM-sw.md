# Software Best Known Methodology

## TLDR

This page defines the software philosophy and implementation style expected by FROG workshop issues.

Use this page when specifying software that proves or uses the RTL. The main thing to notice is that target programs, runtime behavior, and generated images must be explicit enough for builder, DV, and FPGA flows to share.

Purpose: define the software philosophy and implementation style expected by FROG workshop issues.

## Philosophy

FROG software is platform software for proving and using the RTL. It should be
small, explicit, and close to the hardware contract. The software stack exists
to build RISC-V programs into reproducible images, exercise MMIO and memories,
drive visible FPGA behavior, and give DV deterministic programs to run.

This BKM owns the software platform contract. Keep separate leaf specs only when
they capture concrete behavior, such as the seeded `c-smoke` image flow.

## Platform Stack

| Area | Expected Implementation Style |
| --- | --- |
| Startup | `crt0` owns reset entry, stack setup, data/bss setup when required, and handoff to C or assembly programs. |
| Linker | The linker script owns memory placement, sections, and software-image-visible regions such as IMEM, DMEM, VGA text, and VGA font data. |
| Runtime | Keep runtime helpers minimal and freestanding. Avoid host-library assumptions that do not exist on the RISC-V target. |
| Device APIs | MMIO, VGA, UART, buttons, LEDs, seven-segment, and scratch APIs should be thin wrappers over documented addresses and bit meanings from `cfg/memory_map.yaml` / `src/sw/include/frog/memory_map.h`. |
| Display libraries | VGA text/font helpers should expose reusable primitives without hiding memory layout from tests and demos. |
| Console/input | `printf`, `scanf`, UART console, and polling helpers should have deterministic behavior suitable for simulation. |
| Image artifacts | ELF, disassembly/debug views, BIN, HEX, MIF, manifests, and memory images are build outputs declared by the Python builder flow. |

## Program Specs

Workshop-owned programs should explain what they prove, which platform services
they use, and how they are validated in simulation or on FPGA.

## Required Patterns

| Pattern | Requirement |
| --- | --- |
| Hardware contracts are explicit | Software-visible addresses, bitfields, sections, and reset assumptions must trace to project or RTL specs. |
| Simulation first | Software used by DV should run deterministically in builder-driven simulation before depending on board behavior. |
| Reusable libraries stay small | Common code should expose clear primitives for MMIO, display, input, and runtime behavior. |
| Generated artifacts are not source | ELF/MIF/BIN/HEX/debug artifacts are produced by the builder and should not be committed. |
| Specs evolve with programs | When a program exposes a missing platform contract, update the platform spec in the same issue or PR. |

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Treating software specs as source mirrors | The spec should describe intent and contracts, not list every implementation line. |
| Hidden memory-map assumptions | DV, RTL, FPGA, and SW drift when addresses live only in C code. |
| Host-dependent runtime behavior | Target software must run on the FROG RISC-V environment, not the host OS. |
| Committing generated images | Build artifacts make reviews noisy and stale quickly. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/src/sw/BKM-sw.md` | This file: software philosophy and platform patterns. |
| `wiki/src/sw/platform-stack/startup.md` | Reset entry and early startup contract. |
| `wiki/src/sw/platform-stack/linker.md` | Linker memory layout and image-facing sections. |
| `wiki/src/sw/platform-stack/software-image-artifacts.md` | Generated software-image manifest and artifact contract. |
| `wiki/src/sw/platform-stack/program-integration.md` | Named software selector integration with builder and DV flows. |
| `wiki/src/sw/programs.md` | Workshop-owned software programs. |
| `src/sw/include/frog/` | Public software headers. |
| `src/sw/runtime/` | Runtime and startup support code. |
| `src/sw/assets/` | Fonts and other software image assets. |

Startup, linker, runtime, device APIs, and software-image selectors are part of
this BKM.

## How Issues Should Reference This BKM

Name `wiki/src/sw/BKM-sw.md` for platform-stack or program issues. Create and
name a concrete platform or program spec only when the issue adds real contract
details that would make this BKM too crowded.

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Does the software behavior trace to a spec? | Yes, through platform-stack or program specs. |
| Are memory and MMIO assumptions documented? | Yes, in system architecture, RTL, or SW specs. |
| Can the behavior be built through the builder? | Yes, through declared software-image or dependent targets. |
| Is simulation coverage considered first? | Yes, unless the behavior genuinely requires FPGA hardware. |
