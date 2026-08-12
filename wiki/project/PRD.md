# FROG Product Requirements Document (PRD)

## TLDR

FROG is an academic, FPGA-based computer system built around an RV32I-based
processor. The final product must run freestanding software, expose useful
memory-mapped and board-visible peripherals, support host control through UART,
and operate as an integrated system on the DE10-Lite board.

This document defines the intended final product and its product-level success
criteria. Individual capabilities may still be under development; the linked
architecture and subsystem specifications own their detailed contracts and
current implementation status.

## Product Overview

FROG combines a processor, instruction and data memory, memory-mapped I/O,
software, verification environments, project tools, and a physical FPGA target
into one small computer platform. A software image can execute on the processor,
interact with switches and keys, drive LEDs and seven-segment displays, receive
keyboard input, and produce a VGA text display. A host can use the UART debug
path to inspect or modify memory, control processor execution, and load software
images.

The [System Architecture](system-architecture.md) defines how these parts fit
together. This PRD instead defines why the product exists and what the completed
system must accomplish.

## Purpose

FROG is a final-year academic project intended to demonstrate an understandable,
reviewable computer system across RTL, verification, embedded software, tools,
and FPGA integration. It provides a concrete platform for developing processor
and peripheral logic in simulation, running freestanding RISC-V software, and
then observing the same system through physical DE10-Lite inputs and outputs.

The product should remain small enough for a student, developer, or reviewer to
trace behavior from a program and architectural instruction effects through
memory-mapped peripherals to visible board behavior.

## Intended Users And Use Cases

| User | Representative use case |
| --- | --- |
| Student or project developer | Study, implement, debug, and extend an integrated processor, peripheral, software, and FPGA platform. |
| Software developer | Build a freestanding image, execute it in the FROG memory map, and interact with the platform through documented software APIs. |
| Verification engineer or reviewer | Run focused component and system tests, compare committed processor behavior with an architectural model, and inspect actionable evidence. |
| Demonstrator | Program a DE10-Lite system and show software responding to board inputs, updating board outputs, accepting keyboard input, and producing VGA text output. |
| Host-tool user | Control a connected target, inspect or modify memory, and load a generated software image through the UART debug interface. |

FROG is an academic and engineering platform. This PRD does not define a
commercial product or commercial customer requirements.

## Core Product Capabilities And Requirements

### RV32I-Based Processor Execution

- The system must contain an RV32I-based 32-bit processor that fetches,
  executes, and retires supported instructions while preserving architectural
  register, control-flow, and memory effects.
- The exact supported instruction and encoding matrix must be documented and
  backed by architectural evidence. This PRD does not claim complete RV32I
  conformance before that evidence exists.
- The intended final processor must provide the bounded machine-mode CSR,
  illegal-instruction trap, and `mret` recovery capability defined by the
  processor architecture contracts. This requirement does not imply broader
  privileged modes, interrupts, or unrestricted privileged-architecture
  support.

Detailed processor behavior belongs to the [RTL High-Level Architecture
Specification](../src/rtl/HAS.md), [CPU
MAS](../src/rtl/MAS/MAS_rv_cpu.md), and [CSR
MAS](../src/rtl/MAS/MAS_rv_csr.md).

### Memory, LOAD/STORE, And MMIO

- The processor must execute from instruction memory and use data memory for
  program data, runtime state, and software-visible results.
- Supported LOAD and STORE operations must route by address to the documented
  memory or MMIO region and preserve the defined access width, byte-lane, and
  read/write behavior.
- MMIO must expose the implemented platform inputs, outputs, display control,
  and keyboard state through one shared software-visible memory map.
- CPU and permitted halted-debug accesses must use the same architectural
  memory-map contract rather than separate incompatible board behavior.

The exact map and access semantics are owned by the [System
Architecture](system-architecture.md) and [Memory Subsystem
MAS](../src/rtl/MAS/MAS_memory_subsystem.md).

### Software Images And Execution

- FROG must build freestanding RISC-V programs into reproducible software
  images containing the memory regions required by the selected program.
- A software image must provide reset entry, memory placement, runtime setup,
  and a deterministic handoff to its program without requiring a host operating
  system on the target.
- The platform must support programs that exercise memory, MMIO, display,
  keyboard, console, and board-visible behavior through documented software
  interfaces.
- The final FPGA flow must select one coherent generated image for instruction,
  data, VGA text, and VGA font initialization or loading.

Software behavior and image formats are owned by the [Software Best Known
Methodology](../src/sw/BKM-sw.md), [Software Image
Artifacts](../src/sw/platform-stack/software-image-artifacts.md), and [Program
Integration](../src/sw/platform-stack/program-integration.md).

### UART Debug And Host Control

- The connected system must provide an 8-N-1 UART debug transport through which
  a host can identify the target, read and write permitted addresses, and
  control processor halt, reset-PC, and resume behavior.
- The host path must support loading the initialized regions of a generated
  software image while preventing the processor from executing a partially
  loaded image.
- Protocol failures must be reported deterministically and must not silently
  perform an unintended memory or control operation.

The packet, bridge, and host behavior are specified by the [UART/debug
MAS](../src/rtl/MAS/MAS_uart.md) and [UART CLI
PRD](../tools/uart-cli/PRD.md).

### PS/2 Keyboard Input

- FROG must accept receive-only PS/2 keyboard frames, preserve received scan
  codes and error status, and expose them to software through MMIO.
- Software must be able to consume valid Set-2 scan codes through a nonblocking
  input path and translate the documented keyboard subset for interactive or
  demonstrator programs.

Detailed receive, FIFO, MMIO, and software behavior belongs to the [PS/2
MAS](../src/rtl/MAS/MAS_ps2.md) and [Platform Software Library
Contract](../src/sw/platform-stack/platform-libraries.md).

### VGA Text Output

- The system must produce a 640x480 VGA signal containing a software-writable
  80x30 character display with an 8x16 font.
- Software and the host debug path must be able to initialize or update the
  text and font memories and select the documented global text colors.
- Display scanout must continue in its pixel-clock domain while remaining
  coherent with the documented memory and clock-domain-crossing assumptions.

The display contract is owned by the [VGA
MAS](../src/rtl/MAS/MAS_vga.md) and [VGA Text Display Software
Contract](../src/sw/platform-stack/display.md).

### DE10-Lite Board Operation

- The final system must operate on the DE10-Lite FPGA board using its 50 MHz
  reference clock for the processor/platform and a 25 MHz VGA pixel clock.
- Software must be able to read the ten switches and two keys and drive the ten
  red LEDs and six eight-bit seven-segment outputs through MMIO.
- `KEY[0]` must provide the documented system-reset behavior; `KEY[1]` remains
  an application input.
- The physical system must bind UART, receive-only PS/2, and VGA to the declared
  board pins and electrical-safety contract.
- Board realization must use the same processor, memory map, peripheral, and
  software contracts exercised before FPGA deployment.

Board behavior is specified by the [DE10-Lite Board
Contract](../src/fpga/de10_lite/board.md), [Clocks And
Reset](../src/fpga/de10_lite/clocks-and-reset.md), and [FPGA Wrapper
MAS](../src/rtl/MAS/MAS_fpga_wrappers.md).

## Non-Goals And Product Boundaries

- FROG is not required to provide a hosted operating system or general-purpose
  application environment; target software is freestanding and close to the
  hardware contract.
- The product does not claim complete RV32I conformance until the supported
  instruction and policy matrix has executable evidence. RISC-V extensions
  beyond the intended RV32I-based scope are not product requirements.
- The bounded machine-mode CSR/trap capability does not require user or
  supervisor modes, virtual memory, general interrupt delivery, or a complete
  privileged-architecture implementation.
- VGA provides the documented text display; a framebuffer, GPU, sprites, and
  general graphics acceleration are not required.
- PS/2 support is receive-only. Keyboard transmit commands, interrupt-driven
  input, alternate keyboard layouts, Unicode, and comprehensive keyboard
  identity handling are not required.
- UART is the host debug, control, and image-loading path. A CPU-driven UART
  terminal or operating-system console is not required by the current product
  contract.
- FROG is not intended to mirror every implementation detail in this PRD;
  implementation-level behavior remains in the owning architecture and
  subsystem specifications.

## Product-Level Success And Acceptance Criteria

The intended final product is successful when all of the following are true:

- A generated freestanding software image starts at reset, executes through the
  RV32I-based processor, and produces its declared architectural and
  software-visible results without undocumented instruction or memory behavior.
- The supported instruction/policy matrix and bounded machine-mode CSR,
  illegal-instruction trap, and `mret` path have committed-instruction evidence
  consistent with their architectural contracts.
- Instruction memory, data memory, LOAD/STORE routing, and MMIO operate together
  so software can observe inputs and drive the documented platform outputs.
- UART host control can communicate with the integrated target, perform its
  documented debug operations, load a coherent software image, and safely
  return the processor to execution.
- A connected PS/2 keyboard can deliver documented input events to software,
  and VGA produces the documented text display from software-controlled text,
  font, and color state.
- The DE10-Lite implementation runs the selected final demonstration image and
  exhibits the declared switch, key, LED, HEX, UART, PS/2, and VGA behavior.
- Validation proceeds simulation-first: applicable component, processor,
  reference-model, software-image, and SoC integration checks pass before
  board-specific synthesis, timing, programming, and physical acceptance are
  used as final hardware evidence.
- Failures at each applicable validation level provide enough evidence to
  identify the broken product contract rather than relying on visual success or
  undocumented manual steps.

Exact tests, regression levels, commands, simulator constraints, FPGA flows,
and retained evidence remain in the [DV Best Known
Methodology](../src/dv/BKM-dv.md), [Verification
Plan](../src/dv/verification_plan.md), [SoC Integration Test
Contract](../src/dv/tests/soc-integration.md), and [FPGA Best Known
Methodology](../src/fpga/BKM-fpga.md).

## Related Specifications

| Document | Relationship to this PRD |
| --- | --- |
| [F.R.O.G Overview](../README.md) | Introduces FROG and directs readers to the appropriate documentation area. |
| [System Architecture](system-architecture.md) | Defines the system structure, memory map, clock domains, and cross-discipline ownership. |
| [Final Project Capabilities](../issues/final-project-capabilities.md) | Records the end-state capability and final handoff categories from which project work is decomposed. |
| [RTL HAS and MAS documents](../src/rtl/HAS.md) | Own processor, memory, peripheral, interface, and timing behavior. |
| [Software platform specifications](../src/sw/BKM-sw.md) | Own startup, linker, runtime, device APIs, software programs, and image artifacts. |
| [DV specifications](../src/dv/BKM-dv.md) | Own verification architecture, regression policy, reference comparison, and confidence evidence. |
| [FPGA specifications](../src/fpga/BKM-fpga.md) | Own DE10-Lite realization, clock/reset, pin, build, programming, and hardware-validation policy. |
| [Project Best Known Methodology](BKM-project.md) | Owns issue-driven development, traceability, reviewability, checked-in documentation, generated-artifact policy, and spec/source alignment. |

This product contract does not replace the Project BKM. The existing
methodology requirements for traceability, simulation-first development,
reviewable changes, checked-in documentation, source/spec alignment, and
generated-artifact handling remain in force without being duplicated as
product boundaries.
