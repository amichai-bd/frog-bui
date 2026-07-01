# Module Architecture Specification: Memory Subsystem

## TLDR

This page is about Module Architecture Specification: Memory Subsystem. This page define the grouped memory subsystem contract for instruction memory, data memory, MMIO, VGA text/font windows, UART/debug memory access, and platform-facing state.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the grouped memory subsystem contract for instruction memory,
data memory, MMIO, VGA text/font windows, UART/debug memory access, and
platform-facing state.

## Purpose

The memory subsystem owns address decoding and memory-visible side effects. It
does not own CPU instruction semantics or VGA scanout internals.

## Address Map

The bootstrap source of truth is `cfg/memory_map.yaml`; `rv_pkg.sv` mirrors it
for RTL consumers.

| Region | Package Constant | Contract |
| --- | --- | --- |
| IMEM | `FROG_IMEM_BASE_ADDR`, `FROG_IMEM_SIZE_BYTES` | CPU instruction fetch and debug load path. |
| DMEM | `FROG_DMEM_BASE_ADDR`, `FROG_DMEM_SIZE_BYTES` | CPU load/store data memory and debug load path. |
| MMIO | `FROG_MMIO_BASE_ADDR`, `FROG_MMIO_SIZE_BYTES` | Platform control/status aperture. |
| UART debug | `FROG_UART_DEBUG_BASE_ADDR`, `FROG_UART_DEBUG_SIZE_BYTES` | UART/debug control window inside MMIO. |
| VGA text | `FROG_VGA_BASE_ADDR`, `FROG_VGA_SIZE_BYTES` | CPU/debug-visible text memory window. |
| VGA font | `FROG_VGA_FONT_BASE_ADDR`, `FROG_VGA_FONT_SIZE_BYTES` | CPU/debug-visible font memory window. |

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_memory_subsystem` | CPU IMEM request, core DMEM request, debug request, FPGA inputs, VGA outputs, memory responses. | Top-level memory fanout for IMEM, DMEM, MMIO, VGA text/font, and debug accesses. | Integration valid/response flops use `DFF_RST_EN`; CDC exceptions for VGA clock crossings must be documented. | One selected region per request, known response when valid, no overlapping decode. | Memory-map constants, `t_core2mem_req`, `t_debug_mem_req`, `t_fpga_inputs`, `t_vga_outputs`. | Memory scoreboard sees load/store response and debug load visibility. | Issue #14 creates the shell; later issues fill devices. |
| `rv_imem` | Word address, read enable, debug request/response, instruction output. | Provides instruction words and debug load access. | Memory array may use documented memory inference or `DFF_MEM`; read-valid state uses macros. | Address in range, debug/core arbitration known. | `FROG_IMEM_*`, `t_debug_mem_req`, `t_debug_mem_resp`. | Software-image and instruction-fetch tests. | Issue #14 shell; issue #19 image artifacts. |
| `rv_dmem_ram` | Word address, read/write enables, byte enables, write data, debug request/response, read data. | Owns data-memory storage array with byte write enables. | Storage may use memory inference; ordinary debug response flops use macros. | Byte enable legal, address in range, no write on read-only path. | `t_debug_mem_req`, `t_debug_mem_resp`. | Load/store directed tests and debug memory checks. | Issue #15 strengthens load/store behavior. |
| `rv_dmem_wrap` | CPU-stage address/data/control plus debug request/response; emits `rd_data_Q104H`. | Aligns addresses, applies byte enables/sign extension, and wraps data RAM timing. | Response register uses `DFF_RST_EN`; memory inference exception recorded for RAM. | Misaligned or illegal byte-enable behavior is explicit; read data known when valid. | `mmio_read_data_from_word`, `t_debug_mem_req`, `t_debug_mem_resp`. | Load sign/zero-extension checks. | Issue #14/#15. |
| `rv_ls` | Core memory request, FPGA inputs/outputs, VGA outputs, debug memory request, data response. | Decodes load/store addresses across DMEM, MMIO, and VGA memory windows. | Region-select and response flops use macros. | Exactly one region selected or error, request stable while held. | `t_core2mem_req`, `t_debug_mem_req`, memory-map constants. | Memory/MMIO side effects represented in retire trace. | Issue #14. |
| `rv_mmio` | Core/debug request, FPGA inputs, FPGA outputs, VGA color/status, `rd_data_Q104H`. | Owns MMIO registers, board-visible outputs, PS2 status/control fields, and VGA text color/status registers. | MMIO registers reset to `MMIO_REGS_RESET_VALUE` through `DFF_RST_VAL` or `DFF_RST_EN`. | Read-only writes rejected/ignored as specified, known status, stable held response. | `t_mmio_regs`, `t_mmio_ps2_status`, `t_fpga_inputs`, `t_fpga_outputs`, `t_vga_color`, `t_vga_status`. | MMIO tests and software-driven board-state checks. | Issues #21, #22, #24, #27. |
| `rv_uart_debug_ctrl` | Debug memory request/response, CPU halt ack, halt request, PC reset. | Bridges UART/debug memory operations to CPU halt/reset and debug memory transactions. | Request/response state uses macros; UART packet behavior belongs to `MAS_uart.md`. | No debug reset without halt protocol, known status response. | `t_debug_mem_req`, `t_debug_mem_resp`. | Debug load/reset smoke and later UART CLI tests. | Issues #22-#23. |

## VGA Relationship

VGA text/font memories are memory-map regions owned by this subsystem for CPU
and debug access. Pixel scanout, timing, font lookup, and visible output
behavior are owned by `wiki/src/rtl/MAS/MAS_vga.md`.

## Software Image Loading

IMEM, DMEM, VGA text, and VGA font initialization must remain compatible with
builder-owned software image artifacts. Generated image outputs stay in
`workdir/` and are not source.
