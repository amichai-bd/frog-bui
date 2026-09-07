# RTL Module Interface Ledger

This page names the planned RTL module groups, assigns each group to an owning MAS, and gives later ordered issues a predefined slot for interface, state, assertion, and validation details.

Use this page before implementing or reviewing the related RTL module or subsystem. Focus on the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.


This ledger is the clean-rebuild contract for module ownership. It must stay
aligned with the MAS files and implementation.

## Ledger Rules

| Rule | Contract |
| --- | --- |
| MAS ownership | Every RTL module belongs to one owning MAS before implementation. |
| Planned status | `planned` means the interface is expected but implementation is deferred to a later ordered issue. |
| Spec alignment | Implementing or changing a module updates its owning MAS and this ledger in the same PR. |
| Package dependency | Shared records, enums, and constants come from `src/rtl/rv_cpu/rv_pkg.sv` unless a later issue justifies another package. |
| Sequential style | Ordinary flops use `src/rtl/common/macros.svh`; direct `always_ff` exceptions are recorded in the owning MAS. |
| Coding and naming style | All modules follow the single project-wide convention in `wiki/src/rtl/BKM-RTL.md`; this ledger does not redefine it. |

## CPU Core And Control

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `rv_cpu` | `wiki/src/rtl/MAS/MAS_rv_cpu.md` | #12/#14 | baseline-implemented | Scalar clock/reset/debug plus typed memory and retire records, including `core2dmem_ready_Q103H`. | #15 | CPU integration boundary and retire/trace source; memory stage owned by `rv_ma`. |
| `rv_ctrl` | `wiki/src/rtl/MAS/MAS_cpu_control.md` | #13/#14 | implemented | Instruction/branch-feedback input to `t_dec_ctrl`, `t_if_ctrl`, `t_exe_ctrl`, `t_ma_ctrl`, and `t_wb_ctrl` outputs, including load/store decode and width-relative byte enables. | #15 | One module owning both instruction classification and pipeline steering, hazards, flush, debug hold, and retire qualification. |
| `rv_csr` | `wiki/src/rtl/MAS/MAS_rv_csr.md` | #130 | implemented | Q102H `t_csr_req` + valid and `t_csr_trap_req`; Q104H `t_retire` + valid; Q102H `t_csr_resp`. | none for #130 | Owns `csr_state`/`next_csr_state`, 64-bit counter pairs, masks/WARL, trap values, and redirect targets. Uses `DFF_RST_VAL` (no direct `always_ff`) plus known/aligned/mask assertions. DV hooks: committed CSR/trap trace, `tb_csr_smoke`, raw-instruction model, flushed/reset/debug-held suppression, and executable trap runtime. |

## CPU Datapath

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `rv_if` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #12 | implemented | `t_if_ctrl`, branch target, IMEM request/result, PC/instruction payloads. | none | Fetch PC, branch redirect consumption, and instruction observation; combinational IMEM read is architectural. |
| `rv_dec` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #12 | implemented | `t_dec_ctrl`, `ready_Q101H`, `t_wb2rf_req`, PC/instruction input, Q102H operands/immediate output. | #15 | Source-address staging, register-file read, and immediate construction. |
| `rv_regfile` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #12 | implemented | Two Q102H read addresses, `t_wb2rf_req`, and two Q102H read data outputs. | none | Register storage, x0 suppression, and Q104H-to-Q102H write-to-read bypass. |
| `rv_exe` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #12 | implemented | `t_exe_ctrl`, operand payloads, Q103H/Q104H forwarding data, CSR response, branch/ALU/store outputs. | #15 | Operand forwarding, ALU, branch decision, CSR write data, and execute result. |
| `rv_ma` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #14 | implemented | `t_ma_ctrl`, memory request record, pre-writeback data, Q103H-to-Q104H staging. | #15 | Memory-access request construction and pre-writeback data. |
| `rv_wb` | `wiki/src/rtl/MAS/MAS_cpu_datapath.md` | #13/#14 | implemented | `t_wb_ctrl`, final writeback request, `t_retire` including memory-effect fields, retire valid. | #15 | Writeback selection, x0 suppression, and committed retire record. |

## Memory Subsystem

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `rv_memory_subsystem` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #14/#24/#27/#184/#214 | implemented | IMEM fetch, CPU load/store, `host_mem_req/ready/resp`, FPGA, VGA, PS2, and application-UART typed records. | #34 | Live host access is independent for DMEM/MMIO and locally serialized for shared IMEM-data/VGA ports; CPU execution is not globally halted. |
| `rv_imem` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #14/#214 | implemented | Combinational fetch plus serialized CPU/host second-port word access. | #19 | Fetch remains active during host/image access. |
| `rv_dmem_ram` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #14/#214 | implemented | Dual-port CPU/host word RAM with byte enables. | #15 | Different-word accesses run in parallel; same-word host access waits. |
| `rv_ls` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #14/#24 | implemented | `t_core2mem_req` fanout to IMEM/DMEM/MMIO/VGA regions with lane positioning. | None | Load/store region decode; folded former `rv_dmem_wrap` shaping. |
| `rv_mmio` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #14/#21/#24/#27/#184 | implemented | Core word request, FPGA inputs/outputs, masked board MMIO registers, synchronized VGA status, and typed PS2/UART status and side-effect controls. | None | HEX/LEDR/SW/KEY/VGA, PS2, and application-UART data/status/control semantics implemented. |
| `rv_uart_host_ctrl` | `wiki/src/rtl/MAS/MAS_memory_subsystem.md` | #22/#214 | implemented | Typed UART host request/response, host-memory ready/valid, and explicit CPU halt/reset controls. | FPGA integration issue | Peek/poke runs live; halt is optional and reset-PC remains halt-qualified. |

## VGA Subsystem

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `rv_vga_subsystem` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | CPU/host text-font memory access plus VGA output/status records. | #34 | VGA text/font integration, display scanout, and builder-owned fitted MIF reload are complete; safe programming remains separate. |
| `rv_graphics_engine` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | VGA pixel clock, text/font read ports, color/status records. | #25/#26 | Text/font pixel generation implemented; software library/demo deferred. |
| `rv_vga_sync_gen` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | Pixel clock/reset to sync, blanking, and coordinate counters. | #47 | 640x480 timing and the portable 25 MHz board wrapper are implemented; physical display evidence remains deferred. |
| `rv_vga_text_mem_wrap` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | CPU/host text-memory access plus VGA read port. | None | CPU/host/VGA text memory access wrapper. |
| `rv_vga_text_ram` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | Dual-clock text RAM storage. | None | Storage array and builder-owned FPGA MIF reload are implemented. |
| `rv_vga_font_mem_wrap` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | CPU/host font-memory access plus VGA read port. | None | CPU/host/VGA font memory access wrapper. |
| `rv_vga_font_ram` | `wiki/src/rtl/MAS/MAS_vga.md` | #24 | implemented | Dual-clock font RAM storage. | None | Storage array and builder-owned FPGA MIF reload are implemented. |

## UART Host Controller

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `uart_ctrl` | `wiki/src/rtl/MAS/MAS_uart.md` | #22/#184 | implemented | UART pins plus typed packet/MMIO/host/application-input request-response records. | none | One packet dispatcher owns host/control and live application input. |
| `uart_ctrl_rx` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | UART RX pin to byte-valid/data/frame-error. | none | 8-N-1 receive timing and frame-error reporting. |
| `uart_ctrl_tx` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | Byte-valid/data to UART TX pin with ready. | none | 8-N-1 transmit timing. |
| `uart_application_input` | `wiki/src/rtl/MAS/MAS_uart.md` | #184/#180 | implemented | Validated packet payload to typed CPU-MMIO input FIFO request/status. | none | Atomically enqueues one-to-four raw or host-mapped Set-2 bytes; CPU may pop while running; full FIFO returns busy without partial enqueue. Source arbitration is software-owned. |
| `uart_ctrl_packet_rx` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | RX byte stream to decoded typed command and CRC/frame counters. | #23 | Fixed-packet decode complete; streamed burst payload deferred. |
| `uart_ctrl_packet_tx` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | Response fields and remaining burst count to fixed serialized UART response packet. | none | One packet is emitted for each response beat. |
| `uart_ctrl_cr_mmio` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | UART-control MMIO request/response to standalone board-visible registers. | #23 | SoC memory-map binding deferred. |
| `uart_ctrl_standalone` | `wiki/src/rtl/MAS/MAS_uart.md` | #22 | implemented | Standalone UART demo wrapper around controller and board pins. | none | CPU-debug commands report unsupported in standalone mode. |

## PS2 Input

| Module | Owning MAS | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `ps2_keyboard` | `wiki/src/rtl/MAS/MAS_ps2.md` | #27, #269 | implemented | PS2 pins, enable/typed clear/pop controls, eight-entry FIFO/status outputs, receiver debug event, and sticky synchronized-clock activity. | #28/FPGA integration | FIFO ordering, per-entry flags, sticky errors/activity, clear, and overflow behavior implemented. |
| `ps2_keyboard_rx` | `wiki/src/rtl/MAS/MAS_ps2.md` | #27, #269 | implemented | Synchronized PS2 pins to scan-code valid/data, parity/frame error, falling-clock event, and bit-count debug outputs. | FPGA integration | Receive-only 11-bit frame decode implemented; raw clock event is diagnostic only; transmit/commands/timeouts deferred. |

## FPGA Wrapper Group

| Module | Owning Spec | Owner Issue | Status | Interface Contract | Deferred Completion | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `frog_cpu_de10_lite_top` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #31 | implemented | DE10-Lite board pins to CPU, memory subsystem, UART, PS2, and VGA records. | #33-#34 | Board integration and #32 build flow are complete; later issues own reload and programming. |
| `frog_clock_divider` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #31 | implemented | Clock/reset to portable even-integer divided clock. | None | Portable board clock contract is complete; vendor PLL replacement remains optional. |
| `frog_de10_25mhz_pll` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #31 | implemented | Stable 50 MHz reference to 25 MHz VGA clock/lock wrapper. | None | Portable board clock contract is complete; vendor PLL replacement remains optional. |
| `rv_button_reset_sync` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #31 | implemented | Async assertion and two-flop synchronous reset release. | complete | DE10-Lite keys are board-debounced; release is synchronized per domain. |
| `frog_quartus_imem` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #32 | implemented | MAX 10 dual-port instruction M9K, falling-edge address capture with unregistered fetch output, rising-edge debug/data port. | #33 | Quartus-only physical realization; base-SOF MIF binding is complete, while post-fit reload-node discovery remains deferred. |
| `frog_quartus_dmem` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #32 | implemented | MAX 10 byte-enabled data M9K with Q103H/Q104H hold behavior. | #33 | Quartus-only physical realization; base-SOF MIF binding is complete, while post-fit reload-node discovery remains deferred. |
| `frog_quartus_vga_lane` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #32 | implemented | Internal initialized 8-bit MAX 10 dual-clock M9K lane. | #33 | Four instances per VGA memory; post-fit reload-node discovery remains deferred. |
| `frog_quartus_vga_ram` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #32 | implemented | Four byte-lane MAX 10 dual-clock M9Ks for CPU word and pixel byte access. | #33 | Shared by text/font instances; base-SOF MIF binding is complete, while post-fit reload-node discovery remains deferred. |
| `frog_de10_joystick` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #267 (retrospective) | implemented | 50 MHz reference plus platform clock/reset to two 12-bit samples. | PR review | Board-only ADC binding; physical acceptance recorded in joystick-validation.md. |
| `frog_joystick_sampler` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #267 (retrospective) | implemented | ADC command/response to retained X/Y samples on platform clock. | PR review | Digital response injection supported by MMIO smoke. |
| `frog_joystick_button` | `wiki/src/rtl/MAS/MAS_fpga_wrappers.md` | #267 (retrospective) | implemented | Active-low digital pin to synchronized, debounced pressed level. | PR review | 250000-cycle qualification on both edges; physical acceptance recorded. |
