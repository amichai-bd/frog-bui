# RTL Module Interface Ledger

Purpose: name the planned RTL module groups, assign each group to an owning MAS,
and give later ordered issues a predefined slot for interface, state, assertion,
and validation details.

This ledger is seeded from `wiki/src/rtl/reference/module-interface-map.md`.
The reference map is a hint; this ledger is the clean-rebuild contract that
must stay aligned with the MAS files and implementation.

## Ledger Rules

| Rule | Contract |
| --- | --- |
| MAS ownership | Every RTL module belongs to one owning MAS before implementation. |
| Planned status | `planned` means the interface is expected but implementation is deferred to a later ordered issue. |
| Spec alignment | Implementing or changing a module updates its owning MAS and this ledger in the same PR. |
| Package dependency | Shared records, enums, and constants come from `src/rtl/rv_cpu/rv_pkg.sv` unless a later issue justifies another package. |
| Sequential style | Ordinary flops use `src/rtl/common/macros.svh`; direct `always_ff` exceptions are recorded in the owning MAS. |

## CPU Core And Control

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `rv_cpu` | `wiki/src/rtl/MAS/MAS_rv_cpu.md` | planned | CPU integration boundary and retire/trace source. |
| `rv_ctrl` | `wiki/src/rtl/MAS/MAS_cpu_control.md` | planned | Pipeline steering, hazards, flushes, and debug hold. |
| `rv_ctrl_decode` | `wiki/src/rtl/MAS/MAS_cpu_control.md` | planned | Instruction classification and control-record construction. |
| `rv_csr` | `wiki/src/rtl/MAS/MAS_rv_csr.md` | planned | Machine CSR state, trap/redirect response, and retire counters. |

## CPU Datapath

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `rv_if` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | planned | Fetch PC, instruction capture, and branch-target fetch tracking. |
| `rv_dec` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | planned | Register-file read and immediate construction. |
| `rv_exe` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | planned | ALU, branch decision, CSR write data, and execute result. |
| `rv_ma` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | planned | Memory-access request construction and pre-writeback data. |
| `rv_wb` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | planned | Register writeback and committed retire record. |

## Memory Subsystem

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `rv_memory_subsystem` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | IMEM, DMEM, MMIO, VGA-memory, and debug-memory integration. |
| `rv_imem` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | Instruction memory and debug access. |
| `rv_dmem_ram` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | Data-memory storage array. |
| `rv_dmem_wrap` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | Data-memory address alignment, byte enables, and read data. |
| `rv_ls` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | Load/store region decode and platform-memory fanout. |
| `rv_mmio` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | MMIO registers and FPGA-visible state. |
| `rv_uart_debug_ctrl` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | planned | CPU debug halt/reset bridge from UART/debug memory requests. |

## VGA Subsystem

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `rv_vga_subsystem` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | VGA text/font memory integration and display scanout. |
| `rv_graphics_engine` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | Text/font pixel generation and visible VGA outputs. |
| `rv_vga_sync_gen` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | VGA timing counters and sync generation. |
| `rv_vga_text_mem_wrap` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | CPU/debug/VGA text memory access wrapper. |
| `rv_vga_text_ram` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | Text memory storage array. |
| `rv_vga_font_mem_wrap` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | CPU/debug/VGA font memory access wrapper. |
| `rv_vga_font_ram` | `wiki/src/rtl/MAS/MAS_vga.md` | planned | Font memory storage array. |

## UART Debug Controller

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `uart_ctrl` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | UART packet controller top. |
| `uart_ctrl_rx` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | UART receive bit timing and frame-error reporting. |
| `uart_ctrl_tx` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | UART transmit bit timing. |
| `uart_ctrl_packet_rx` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | Packet receive, command decode, and CRC/frame counters. |
| `uart_ctrl_packet_tx` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | Packet response serializer. |
| `uart_ctrl_cr_mmio` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | UART-control MMIO response and board output registers. |
| `uart_ctrl_standalone` | `wiki/src/rtl/MAS/MAS_uart.md` | planned | Standalone UART demo/integration wrapper. |

## PS2 Input

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `ps2_keyboard` | `wiki/src/rtl/MAS/MAS_ps2.md` | planned | FIFO/status wrapper for keyboard scan-code events. |
| `ps2_keyboard_rx` | `wiki/src/rtl/MAS/MAS_ps2.md` | planned | PS2 serial receive and parity/frame checking. |

## FPGA Wrapper Group

| Module | Owning MAS | Status | Notes |
| --- | --- | --- | --- |
| `frog_cpu_de10_lite_top` | `wiki/src/fpga/de10_lite/` | planned | Board integration wrapper; detailed FPGA spec arrives in later FPGA issues. |
| `frog_clock_divider` | `wiki/src/fpga/de10_lite/` | planned | Simple generated/derived clock helper if retained. |
| `frog_de10_25mhz_pll` | `wiki/src/fpga/de10_lite/` | planned | Vendor PLL wrapper. |
| `rv_button_reset_sync` | `wiki/src/fpga/de10_lite/` | planned | Button reset synchronizer and debounce behavior. |
