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

The bootstrap source of truth is `cfg/memory_map.yaml`. Named architecture
ownership lives in `wiki/project/system-architecture.md`. `rv_pkg.sv` and
`src/sw/include/frog/memory_map.h` are consumers; do not invent a second map in
MAS text.

| Region | Package Constant | Contract |
| --- | --- | --- |
| IMEM | `FROG_IMEM_BASE_ADDR`, `FROG_IMEM_SIZE_BYTES` | CPU instruction fetch and debug/image-load path. Fetch read is combinational. |
| DMEM | `FROG_DMEM_BASE_ADDR`, `FROG_DMEM_SIZE_BYTES` | CPU load/store data memory and debug load path. |
| MMIO | `FROG_MMIO_BASE_ADDR`, `FROG_MMIO_SIZE_BYTES` | Platform control/status aperture owned by `rv_mmio`. |
| UART debug | `FROG_UART_DEBUG_BASE_ADDR`, `FROG_UART_DEBUG_SIZE_BYTES` | UART/debug control window inside MMIO; stubbed until #22-#23. |
| VGA text | `FROG_VGA_BASE_ADDR`, `FROG_VGA_SIZE_BYTES` | Decoded by `rv_ls`; storage deferred to #24. |
| VGA font | `FROG_VGA_FONT_BASE_ADDR`, `FROG_VGA_FONT_SIZE_BYTES` | Decoded by `rv_ls`; storage deferred to #24. |

## Request And Response Contract

| Field / handshake | Contract |
| --- | --- |
| `t_core2mem_req.cmd` | `MEM_CMD_NONE` / `READ` / `WRITE`. |
| `address` | Byte address from the ALU (`rs1+imm`). |
| `wr_data` | Store data before lane positioning (rs2). |
| `byte_en` | Width-relative enables from `rv_ctrl` (`MEM_BYTE_EN_*`). |
| `is_signed` | Load sign-extension control from `rv_ctrl`. |
| `core2dmem_req_valid_Q103H` | Request present in Q103H. |
| `core2dmem_ready_Q103H` | Memory-stage advance enable. A low value sampled before a rising edge holds the existing Q104H response; every ready-high rising edge, including an idle-request edge, may advance it. |
| `t_core2mem_resp` | Q104H `rd_data` / `valid` / `error` after region fanout and extraction. |
| Timing | Single-cycle request in Q103H, registered response in Q104H for data-side accesses. IMEM fetch remains combinational into Q101H. |

`rv_ls` shifts width-relative byte enables by `address[1:0]`, so memories and
MMIO only see region-local word requests (`t_mem_word_req`). There is no
separate `rv_dmem_wrap` module; wrap behavior is folded into `rv_ls` plus
`rv_dmem_ram`.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_memory_subsystem` | CPU IMEM request, core DMEM request + ready, debug request, FPGA inputs; emits instruction, load data, debug response, FPGA outputs, MMIO regs. | Top-level fanout for IMEM, DMEM, MMIO, VGA text/font decode, and debug accesses. Core and debug share one `rv_ls` path; debug wins only while the CPU is halted. | Response/debug tracking flops use `DFF_RST_EN`. | One selected region per request, known response when valid, no core/debug collision. | Memory-map constants, `t_core2mem_req`, `t_debug_mem_req`, `t_fpga_inputs`. | Memory scoreboard sees load/store response and debug load visibility. | UART/debug controller #22-#23; VGA storage #24. |
| `rv_imem` | Word address, fetch read enable, Q103H `t_mem_word_req`, instruction and Q104H data-word outputs. | Combinational fetch read into Q101H; registered data-side read in Q104H; accepts debug/image-load writes. | Memory-inference `always` exception for the array; data read registered. | Address in range when enabled; instruction known after reset. | `FROG_IMEM_*`, `t_mem_word_req`. | Software-image and instruction-fetch tests. | Image artifacts #19. |
| `rv_dmem_ram` | Q103H `t_mem_word_req`; Q104H read word. | Owns data-memory storage with byte-lane write enables. | Memory-inference `always` exception; registered read. | Byte enable legal, word index in range. | `FROG_DMEM_*`, `t_mem_word_req`. | Load/store directed tests and debug memory checks. | Issue #15 strengthens coverage. |
| `rv_ls` | Core/debug `t_core2mem_req`, region read words; emits per-region `t_mem_word_req` and `t_core2mem_resp`. | Decodes one access into exactly one memory-map region, positions byte lanes, and extracts/sign-extends the Q104H read word. | Region/access/response flops use `DFF_RST_EN`. | Exactly one region or error; no core write to IMEM; known read data when valid. | `t_core2mem_req`, `t_mem_region`, `mem_region_from_addr`, `mmio_*` helpers. | Memory/MMIO side effects represented in retire trace. | VGA storage behind decoded windows #24. |
| `rv_mmio` | `t_mem_word_req`, FPGA inputs; emits Q104H read word, FPGA outputs, `t_mmio_regs`. | Owns the board-register table below. Writable fields mask reserved bits; input and deferred registers ignore writes; unmapped/deferred reads return zero. | Registers use `DFF_RST_VAL` with `MMIO_REGS_RESET_VALUE`; read response uses `DFF_RST_EN`. A low `ready_Q103H` sampled before the edge holds Q104H; a ready-high edge advances it from the current request, including idle/default-zero. | Read-only input writes ignored; known register state; Q104H stable across held edges. | `t_mmio_regs`, `t_fpga_inputs`, `t_fpga_outputs`, `MMIO_*_OFFSET`, `MMIO_*_WR_MASK`. | Builder `-mmio_smoke` runs `tb_mmio_smoke.sv` for all board-register resets/read-writes, masks, supported byte lanes, read-only/unmapped accesses, and response hold. | UART #22, VGA #24, and PS2 #27 fill deferred registers. |
| `rv_uart_debug_ctrl` | Typed UART debug request/response, debug-memory request/response, CPU halt ack, halt request, and PC-reset pulse. | Halt latches until resume; reset-PC and memory/image operations require halt acknowledgement. ISSUE_MEMORY presents one stable request cycle and WAIT_MEMORY waits for the corresponding completion/error. | State, active request, response, halt request, and one-cycle PC-reset pulse use `DFF_RST*`; all reset to idle/zero. | No memory or PC reset without halt acknowledgement; exactly one memory issue per request. | `uart_ctrl_pkg::t_uart_ctrl_debug_*`, `t_debug_mem_req`, `t_debug_mem_resp`. | Direct bridge tests and later UART/SoC integration monitor. | Multi-beat host iteration and SoC top wiring: #23. |

## Board MMIO Register Contract

All registers are naturally aligned 32-bit words at `FROG_MMIO_BASE_ADDR +
offset`. Reads return zero in reserved bits. Byte/halfword stores use the
positioned lane enables supplied by `rv_ls`; implemented writable fields retain
untouched lanes and then apply the field mask. Reset is synchronous active-high.

| Offset | Register | Access | Reset | Implemented field / behavior |
| --- | --- | --- | --- | --- |
| `0x20`-`0x34` | `HEX0`-`HEX5` | RW | `0` | Bits `[7:0]` drive the six seven-segment outputs. |
| `0x38` | `LEDR` | RW | `0` | Bits `[9:0]` drive the red LEDs. |
| `0x3c` | `SW` | RO | live | Bits `[9:0]` sample switches; writes are ignored. |
| `0x40` | `KEY` | RO | live | Bits `[1:0]` sample keys without polarity conversion; writes are ignored. |
| `0x44` | `VGA_TEXT_COLOR` | RW | `0x000000f4` | Bits `[7:0]`; consumed by VGA issue #24. |
| `0x48` | `VGA_STATUS` | RO | `0` | Deferred to #24; reads zero and writes are ignored. |
| `0x4c` | `PS2_DATA` | RO | `0` | Deferred to #27; reads zero and writes are ignored. |
| `0x50` | `PS2_STATUS` | RO | `0` | Deferred to #27; reads zero and writes are ignored. |
| `0x54` | `PS2_CONTROL` | RW | `0` | Bit `[0]` is enable; further behavior is deferred to #27. |

Offsets `0x00`-`0x14` remain reserved for the CPU-visible UART/debug register
binding in issue #23; issue #22 implements the packet/control subsystem and
standalone control-register block without changing `rv_mmio`. Other
unmapped offsets read zero and ignore writes.

## VGA Relationship

VGA text/font memories are memory-map regions owned by this subsystem for CPU
and debug access. Pixel scanout, timing, font lookup, and visible output
behavior are owned by `wiki/src/rtl/MAS/MAS_vga.md`. Until issue #24, `rv_ls`
decodes those windows and `rv_memory_subsystem` returns zero read data.

## Software Image Loading

IMEM, DMEM, VGA text, and VGA font initialization must remain compatible with
builder-owned software image artifacts. Generated image outputs stay in
`workdir/` and are not source.
