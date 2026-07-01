# Module Architecture Specification: VGA

## TLDR

This page is about Module Architecture Specification: VGA. This page define the combined module architecture contract for the VGA text, font, graphics, memory-wrapper, and sync subsystem.

Use this page before implementing or reviewing the related RTL module or subsystem. The main thing to notice is the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


Purpose: define the combined module architecture contract for the VGA text,
font, graphics, memory-wrapper, and sync subsystem.

## Purpose

The VGA subsystem owns visible display timing and pixel generation. CPU/debug
access to text and font memory is part of the memory map, but scanout behavior,
pixel-clock timing, and VGA output records are owned here.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_vga_subsystem` | CPU/debug text/font memory ports, `clk`, `clk_25MHz`, `rst`, color input, and `t_vga_outputs`/`t_vga_status`. | Integrates text/font memory wrappers with graphics engine and sync generation. | CPU-domain response flops use macros; pixel-domain state documents CDC/reset exceptions. | Region select known, VGA outputs known after reset, CDC boundary documented. | `FROG_VGA_*`, `t_debug_mem_req`, `t_debug_mem_resp`, `t_vga_color`, `t_vga_outputs`, `t_vga_status`. | Software-driven display tests and rendered-frame checks. | Issue #24. |
| `rv_graphics_engine` | Pixel clock/reset, text/font read ports, color input, VGA/status outputs. | Converts text/font rows into visible pixels and reports blanking/visible status. | Pixel counters/pipeline flops use macros unless sync helper owns them. | Text/font addresses in range, visible/status known. | `FROG_VGA_TEXT_COLS`, `FROG_VGA_TEXT_ROWS`, `t_vga_color`, `t_vga_outputs`, `t_vga_status`. | Frame/image post-processing checks. | Issue #24. |
| `rv_vga_sync_gen` | Pixel clock/reset to sync, blanking, and coordinate counters. | Generates 640x480-style timing according to parameters. | Counters use `DFF_RST_VAL`/`DFF_RST_EN`. | Counter ranges and sync polarity known. | No package dependency required unless timing moves to package later. | Timing component tests. | Issue #24. |
| `rv_vga_text_mem_wrap` | CPU/debug text memory ports plus VGA text read port. | Arbitrates CPU/debug writes and VGA read access to text memory. | RAM inference/direct `always_ff` exception allowed if documented; response flops use macros. | Address range, byte enable, and stable response checks. | `t_debug_mem_req`, `t_debug_mem_resp`. | Text-memory load/readback tests. | Issue #24. |
| `rv_vga_text_ram` | CPU and VGA RAM ports. | Stores text characters/attributes for scanout. | Memory inference exception allowed and must be documented. | Address range and write-enable checks. | None beyond widths unless package types are added later. | RAM component tests. | Issue #24. |
| `rv_vga_font_mem_wrap` | CPU/debug font memory ports plus VGA font read port. | Wraps font memory for CPU/debug updates and pixel readout. | RAM inference/direct `always_ff` exception allowed if documented; response flops use macros. | Address range, byte enable, and stable response checks. | `t_debug_mem_req`, `t_debug_mem_resp`. | Font-memory load/readback tests. | Issue #24. |
| `rv_vga_font_ram` | CPU and VGA RAM ports. | Stores glyph rows for scanout. | Memory inference exception allowed and must be documented. | Address range and write-enable checks. | None beyond widths unless package types are added later. | RAM component tests. | Issue #24. |

## Clock And Reset Policy

CPU/debug access uses `clk`; scanout uses `clk_25MHz`. Any crossing between
domains must be named in this MAS before implementation and either use a
documented dual-port RAM primitive/inference pattern or explicit synchronizer.
