# Software Best Known Methodology

Purpose: define the software philosophy and implementation style expected by FROG workshop issues.

## Philosophy

FROG software is platform software for proving and using the RTL. It should be
small, explicit, and close to the hardware contract. The software stack exists
to build RISC-V programs into reproducible images, exercise MMIO and memories,
drive visible FPGA behavior, and give DV deterministic programs to run.

The workshop specs split software into platform-stack specs and program specs
so future issues can evolve startup/runtime behavior independently from the
demo and test programs that use it.

## Platform Stack

| Area | Expected Implementation Style |
| --- | --- |
| Startup | `crt0` owns reset entry, stack setup, data/bss setup when required, and handoff to C or assembly programs. |
| Linker | The linker script owns memory placement, sections, and software-image-visible regions such as IMEM, DMEM, VGA text, and VGA font data. |
| Runtime | Keep runtime helpers minimal and freestanding. Avoid host-library assumptions that do not exist on the RISC-V target. |
| Device APIs | MMIO, VGA, UART, buttons, LEDs, seven-segment, and scratch APIs should be thin wrappers over documented addresses and bit meanings. |
| Display libraries | VGA text/font helpers should expose reusable primitives without hiding memory layout from tests and demos. |
| Console/input | `printf`, `scanf`, UART console, and polling helpers should have deterministic behavior suitable for simulation. |
| Image artifacts | ELF, disassembly/debug views, BIN, HEX, MIF, manifests, and memory images are build outputs declared by the Python builder flow. |

## Program Specs

`programs.md` describes the workshop-owned software programs. These are specs
for the programs and libraries that will be created, not a mirror of every
source file. Each program entry should explain what the program proves, why it
exists, which platform services it uses, and how it is validated in simulation
or on FPGA.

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
| `wiki/src/sw/platform-stack/startup.md` | Reset entry, `crt0`, and early platform bring-up. |
| `wiki/src/sw/platform-stack/linker.md` | Linker script, sections, and image placement. |
| `wiki/src/sw/platform-stack/runtime.md` | Freestanding runtime helpers and constraints. |
| `wiki/src/sw/platform-stack/device-apis.md` | MMIO and device wrapper contracts. |
| `wiki/src/sw/platform-stack/display-libs.md` | VGA text/font helper contracts. |
| `wiki/src/sw/platform-stack/console-and-input.md` | Console, UART, and input polling behavior. |
| `wiki/src/sw/platform-stack/software-image-artifacts.md` | ELF, BIN, HEX, MIF, and manifest outputs. |
| `wiki/src/sw/platform-stack/program-integration.md` | How programs bind to the platform stack. |
| `wiki/src/sw/programs.md` | Demo and validation program specs. |
| `src/sw/include/frog/` | Public software headers. |
| `src/sw/runtime/` | Runtime and startup support code. |
| `src/sw/assets/` | Fonts and other software image assets. |

Startup, linker, runtime, device APIs, and software-image selectors are part of
this BKM.

## First Validation Issues

| Area | Issue | Expected Outcome |
| --- | --- | --- |
| Startup, linker, runtime, and image artifacts | 19 | Platform stack baseline and image generation validated. |
| Software platform libraries | 25 | Display, input, and console libraries aligned with specs. |
| Demo programs | 26 | MMIO, VGA, UART, and console demo programs validated. |
| SoC integration tests driven by software images | 28 | Software images used as DV stimulus. |

## How Issues Should Reference This BKM

Name `wiki/src/sw/BKM-sw.md` for platform-stack or program issues. Also name the
concrete platform or program spec being filled, such as
`wiki/src/sw/platform-stack/linker.md` or `wiki/src/sw/programs.md`.

## Review Checklist

| Check | Expected Answer |
| --- | --- |
| Does the software behavior trace to a spec? | Yes, through platform-stack or program specs. |
| Are memory and MMIO assumptions documented? | Yes, in system architecture, RTL, or SW specs. |
| Can the behavior be built through the builder? | Yes, through declared software-image or dependent targets. |
| Is simulation coverage considered first? | Yes, unless the behavior genuinely requires FPGA hardware. |
