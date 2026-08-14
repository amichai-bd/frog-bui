# RTL High-Level Architecture Specification

This page describes the current FROG RTL architecture: its integration
boundaries, shared contracts, CPU pipeline, memory and peripheral subsystems,
clock domains, and architectural validation interface.

Use this page to understand how the major RTL subsystems fit together. Detailed
cycle behavior, state, interfaces, assertions, and known limitations live in
the grouped Module Architecture Specifications (MAS) under
`wiki/src/rtl/MAS/`.

## Scope And Ownership

This HAS owns high-level RTL structure, subsystem boundaries, pipeline timing,
and the relationships between shared packages, module contracts, and validation.
The live module assignments are recorded in
`wiki/src/rtl/MAS/module-interface-ledger.md`, and the concise port index is
`wiki/src/rtl/reference/module-interface-map.md`.

Detailed DV internals, software APIs, FPGA pin assignments, and tool UX are
owned by their respective specifications. Physical DE10-Lite pin and project
constraints live under `wiki/src/fpga/de10_lite/`; this document describes only
the RTL-facing integration boundary.

## DE10-Lite Integration Boundary

`frog_cpu_de10_lite_top` is the physical-board integration boundary. It binds
the DE10-Lite pins to the existing typed CPU/platform interfaces rather than
reimplementing platform behavior in the board wrapper. It connects the CPU,
memory subsystem, UART/debug bridge, PS/2 input, VGA output, switches, keys,
LEDs, and seven-segment displays.

The CPU/platform domain uses the 50 MHz board reference clock. VGA scanout uses
the 25 MHz output of the stable `frog_de10_25mhz_pll` wrapper interface.
Active-low `KEY[0]` asserts reset asynchronously; reset release is synchronized
independently through two flops in each clock domain. The wrapper modules and
their deliberate clock/reset `always_ff` exceptions are specified in
`wiki/src/rtl/MAS/MAS_fpga_wrappers.md`.

Vendor PLL materialization, builder-owned Quartus execution, generated-memory
reload, safe programming, and physical board acceptance remain owned by the
FPGA flow and its named follow-up work rather than this HAS.

## Shared Packages And Interface Types

`src/rtl/rv_cpu/rv_pkg.sv` is the RTL source of truth for shared CPU and
platform vocabulary:

| Category | Owned definitions |
| --- | --- |
| Widths and reset | XLEN, instruction/address/register widths, reset PC, and reset values. |
| Memory map | IMEM, DMEM, MMIO, UART/debug, VGA text, and VGA font base/size constants mirrored from `cfg/memory_map.yaml`. |
| Decode and control | ALU, immediate, branch, memory, writeback, PC-select, decode-class, and CSR enums. |
| Pipeline interfaces | Fetch, instruction, decode/control, execute, memory-access, writeback, and pipeline-flow records. |
| Platform interfaces | Memory/MMIO, debug-memory, FPGA I/O, VGA, PS/2, CSR, and committed-retire records. |
| Shared helpers | Region decode, word indexing, MMIO access formation, byte merge, and load-data extraction. |

RTL modules import and reuse these definitions instead of creating private
encodings or duplicate structs. `cfg/memory_map.yaml` remains the checked-in
address-map seed; until map generation is automated, configuration, RTL, and
software consumers must be reviewed together when an address changes.

`src/rtl/common/macros.svh` owns the ordinary sequential-state macros and the
shared assertion macros. Direct `always_ff` is reserved for documented
exceptions such as CDC/reset synchronizers, generated clocks, vendor
primitives, and special or dual-clock memory inference. Project-wide spelling,
state/next-state naming, formatting, and assertion rules live in
`wiki/src/rtl/BKM-RTL.md`.

## CPU Pipeline And Control

The CPU is a staged, RV32I-based implementation with the following timing
contract:

| Stage | Suffix | Primary responsibility |
| --- | --- | --- |
| Fetch | `_Q100H` | Present the instruction-memory word address. |
| Decode | `_Q101H` | Observe the fetched instruction, decode it, and capture source addresses. |
| Execute | `_Q102H` | Read operands, perform ALU/branch/CSR decisions, and resolve redirects. |
| Memory | `_Q103H` | Construct and issue memory or MMIO requests. |
| Writeback | `_Q104H` | Select the architectural result and publish retirement. |

Instruction memory presents the Q100H fetch result within the same architectural
cycle as Q101H. Portable simulation models that read combinationally. The MAX 10
board realization captures the M9K address on the falling edge and exposes its
unregistered output before the rising-edge Q101H/Q102H boundary, retaining the
architectural fetch stages without adding a pipeline stage. Only instruction
classification, immediate construction, and source-address capture use that
half-cycle; the captured source addresses drive the asynchronous register-file
read throughout the full Q102H execute cycle. A redirect resolved in Q102H
therefore still flushes exactly one younger wrong-path
instruction. Moving fetch across a rising edge would require reworking that
architectural timing contract.

`rv_cpu` is the CPU integration shell. It wires `rv_if`, `rv_ctrl`, `rv_dec`,
`rv_exe`, `rv_csr`, `rv_ma`, and `rv_wb`; it does not duplicate stage state or
derive control policy. `rv_ctrl` is the single owner of instruction
classification, staged control, ready/stall/flush/kill, branch and trap
redirect, debug hold, and retire qualification. Datapath modules own values and
transformations.

Read-after-write correctness is split by producer distance. `rv_exe` forwards
the selected Q103H and Q104H writeback values. `rv_dec` captures source
addresses at the Q101H/Q102H boundary, and `rv_regfile` reads them during Q102H
with a same-cycle Q104H write bypass. A Q103H load dependency holds and replays
the Q102H consumer; `rv_exe` preserves already resolved operand
fallbacks so an unrelated older producer cannot age out during that stall.

Debug halt stops new fetch, drains an in-flight memory operation, and then
freezes the pipeline. Reset, acknowledged debug hold, killed instructions, and
flushed speculative work cannot publish a retire event.

## RV32I-Based Behavior, CSR, And Traps

The implemented baseline includes representative RV32I arithmetic, branch,
jump, load, and store behavior, including wrong-path flush, writeback
forwarding/bypass, and load-use replay. Directed smoke coverage includes LUI,
AUIPC, common integer ALU operations, BEQ/BNE/BLT/BGE, JAL/JALR, SW, LW, LB,
and LBU. This is an implemented RV32I-based capability, not a claim of complete
ISA conformance; exhaustive compliance remains separate validation work.

`rv_csr` owns a bounded machine-mode CSR set, 64-bit cycle/retirement counters,
illegal CSR/SYSTEM detection, synchronous illegal-instruction trap capture,
direct `mtvec` redirect values, and `mret` return values. All six Zicsr
encodings are supported within the documented CSR table. `rv_ctrl` still owns
whether the request is accepted, redirected, flushed, held, or retired, and
`rv_wb` publishes the committed CSR/trap effect.

FENCE behavior, misaligned exceptions, interrupts, privilege expansion,
vectored traps, PMP, virtual memory, debug CSRs, additional exception causes,
and broader privileged behavior are not part of the current RTL contract. The
complete supported CSR table and WARL/read-only behavior are in
`wiki/src/rtl/MAS/MAS_rv_csr.md`.

## Committed Retire Interface

`rv_wb` builds `t_retire` at Q104H from the committed instruction's PC,
instruction word, register writeback, memory effect, CSR effect, and trap
fields. `rv_ctrl` supplies the final `retire_valid_Q104H` qualification.

This stream is the architectural DV boundary: reference models and scoreboards
must not depend on private forwarding, stall, or bubble timing. A valid retire
record describes exactly one committed instruction or architecturally committed
trap; reset, debug-held, killed, and flushed instructions publish nothing.

## Memory And MMIO

`rv_memory_subsystem` integrates instruction memory, data memory, MMIO, VGA
text/font storage, PS/2 state, and halted-debug memory access. `rv_ma` constructs
the Q103H request, and `rv_ls` decodes its effective byte address into exactly
one region, positions write data and byte enables, and formats the registered
Q104H response. IMEM fetch remains combinational; data-side and debug responses
follow the documented registered request/response contract.

`rv_mmio` owns the board-visible register table. Switches and keys are readable;
LEDs, HEX displays, and VGA color are writable; VGA status is read-only; and
PS/2 data/status/control expose FIFO and error behavior. Partial writes preserve
unselected lanes, reserved bits read as zero, read-only writes are ignored, and
unmapped offsets return zero without side effects. Exact offsets, masks, reset
values, and routing are specified in
`wiki/src/rtl/MAS/MAS_memory_subsystem.md`.

Core and debug traffic share the load/store path. Debug memory access is
permitted only after the CPU acknowledges halt, preventing instruction fetch or
architectural execution from racing an image update.

## UART And Debug

The UART subsystem provides 8-N-1 transport, fixed packet framing,
CRC-16/CCITT checking, deterministic command responses, MMIO access, and a
bridge to CPU halt/reset and debug memory. `uart_ctrl_pkg` owns the protocol
enums, records, constants, legality helpers, and CRC function.

`rv_uart_debug_ctrl` enforces halt-before-memory and halt-before-PC-reset. It
issues one stable debug-memory request, waits for completion or error, and
retains halt until resume. Load-image is a host-driven sequence of individually
acknowledged writes, not an autonomous RTL file loader. Packet details,
backpressure, burst semantics, and current host/SoC integration boundaries are
owned by `wiki/src/rtl/MAS/MAS_uart.md`.

## VGA Subsystem

The VGA subsystem provides a software-writable 80x30 text display in a 640x480
visible raster. It owns 4096-byte text and font memories, 8x16 glyph lookup,
25 MHz raster timing, one frame-stable foreground/background color pair, and
synchronized status. The total raster is 800x525 clocks with active-low sync.

CPU/debug access uses the 50 MHz `clk` domain; scanout uses `clk_25MHz`.
Text/font storage uses a portable dual-clock model and board-only MAX 10 M9K
realization. Color crosses into the pixel domain through two sampling flops and
takes effect only at a frame boundary;
visible/hblank/vblank levels cross back through two CPU-domain synchronizer
stages. Same-byte cross-domain read/write collision results are intentionally
device-dependent, so software cannot assume same-edge coherency.

Raster timing, pixel alignment, color mapping, memory inference, and DV hooks
are specified in `wiki/src/rtl/MAS/MAS_vga.md`.

## PS/2 Input

The receive-only PS/2 subsystem synchronizes the external clock and data pins,
samples an 11-bit Set-2 frame on detected falling edges, and retains complete
events in an eight-entry FIFO. Each event carries its scan code plus parity and
frame-error flags. Sticky overflow/parity/frame diagnostics remain visible
until cleared.

`ps2_keyboard_rx` owns pin synchronization and frame decode;
`ps2_keyboard` owns FIFO ordering and clear/pop behavior; `rv_mmio` owns the
software-visible register accesses. An accepted `PS2_DATA` read pops the oldest
entry, while held requests produce no repeated side effect. Transmit, keyboard
commands, interrupts, layout translation, timeout, and hot-plug recovery are
outside the current subsystem.

## Clock, Reset, And CDC Contract

Most RTL runs in the CPU/platform `clk` domain with active-high synchronous
reset. VGA scanout runs in the independent 25 MHz pixel domain with its own
synchronously released reset. The DE10-Lite top asserts both resets from the
same asynchronous board request but releases each one through a destination-
domain synchronizer.

The intentional CDC mechanisms are:

| Crossing | Contract |
| --- | --- |
| PS/2 pins to CPU clock | Two-flop pin synchronization followed by falling-edge detection. |
| VGA text/font storage | Portable dual-clock RAM model and MAX 10 byte-lane M9K realization; stable contents are visible across domains, with device-dependent same-address collision behavior. |
| VGA color to pixel clock | Two sampling flops; the synchronized multi-bit value is committed only at frame start. |
| VGA status to CPU clock | Two-flop synchronization of level signals; no pulses cross. |
| Board reset release | Independent two-flop synchronous release in every destination clock domain. |

These synchronizers, generated-clock helpers, and dual-clock memories are the
documented exceptions to the ordinary sequential macro rule. No other implicit
clock-domain crossing is part of the architecture.

## Module Specification Map

| Area | Owning MAS |
| --- | --- |
| CPU integration | `wiki/src/rtl/MAS/MAS_rv_cpu.md` |
| CPU control | `wiki/src/rtl/MAS/MAS_cpu_control.md` |
| CPU datapath | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` |
| CSR and traps | `wiki/src/rtl/MAS/MAS_rv_csr.md` |
| Memory and MMIO | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` |
| UART and debug | `wiki/src/rtl/MAS/MAS_uart.md` |
| VGA | `wiki/src/rtl/MAS/MAS_vga.md` |
| PS/2 | `wiki/src/rtl/MAS/MAS_ps2.md` |
| DE10-Lite wrappers | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` |

Every implemented module must retain one owning MAS entry and one aligned
ledger entry. New or renamed module contracts update the owning MAS and
`module-interface-ledger.md` together.

## Validation

The hosted RTL source-contract target is:

```text
python tools/build/frog_builder.py -rtl_compile
```

It checks the package, macro, and CPU source contracts and can attempt simulator
compilation when invoked with `-simulator` in an environment that provides the
required tools. Subsystem behavior is additionally owned by the corresponding
CPU, UART/debug, VGA, PS/2, MMIO, regression, and FPGA validation specifications.
Passing ModelSim ASE compilation is not assertion-execution evidence.

## Issue #133 Structural Preservation Boundary

The Issue #133 migration is structural only: explicit package qualification,
local-stage names, RAM/CDC exception visibility, and source checks do not
change the CPU Q100H-Q104H latency, MMIO map, reset polarity, IMEM fetch timing,
UART/PS2 behavior, or FPGA pin/clock contracts. `rtl-structure-audit.md`
records the before/after hierarchy, package map, interface decisions, storage
contracts, assertion closure, and accepted exceptions.
