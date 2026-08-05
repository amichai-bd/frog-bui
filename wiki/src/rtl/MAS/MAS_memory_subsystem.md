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
| `core2dmem_ready_Q103H` | Memory-stage advance enable; held loads keep their Q104H response. |
| `t_core2mem_resp` | Q104H `rd_data` / `valid` / `error` after region fanout and extraction. |
| Timing | Single-cycle request in Q103H, registered response in Q104H for data-side accesses. IMEM fetch remains combinational into Q101H. |

`rv_ls` shifts width-relative byte enables by `address[1:0]`, so memories and
MMIO only see region-local word requests (`t_mem_word_req`). There is no
separate `rv_dmem_wrap` module; wrap behavior is folded into `rv_ls` plus
`rv_dmem_ram`.

## CPU Memory-Access And MMIO Routing

A CPU LOAD or STORE does not select RAM or an FPGA peripheral by instruction
type alone. `rv_exe` calculates the effective byte address from `rs1 + imm`, and
that address determines which memory-map region receives the request. The
following diagram shows the three representative paths implemented today.

```mermaid
flowchart LR
    EXE["rv_exe<br/>Effective address = rs1 + immediate<br/>Store data = forwarded rs2"]
    MA["rv_ma<br/>Memory command, byte address,<br/>access width, and signedness"]

    subgraph MEM["rv_memory_subsystem"]
        LS["rv_ls<br/>Derive the target word index,<br/>position store data in the addressed byte lanes,<br/>and generate byte-enable signals"]
        DMEM["rv_dmem_ram<br/>DMEM storage"]
        MMIO["rv_mmio<br/>MMIO register-offset decoding"]
        LEDREG["LED MMIO register"]
    end

    WB["rv_wb<br/>Write the formatted LOAD result to rd"]
    LEDOUT["fpga_outputs.ledr[9:0]"]
    LEDCHANGE["FPGA-facing LED output changes"]

    EXE --> MA
    MA -->|"Q103H memory request"| LS

    LS -->|"DMEM STORE:<br/>word index, positioned write data,<br/>and byte enables"| DMEM
    LS -->|"DMEM LOAD request"| DMEM
    DMEM -->|"Q104H complete 32-bit read word"| LS
    LS -->|"Extracted and sign- or zero-extended LOAD result"| WB

    LS -->|"MMIO STORE:<br/>local word index, positioned write data,<br/>and byte enables"| MMIO
    MMIO -->|"Clocked and masked register update"| LEDREG
    LEDREG -->|"Low 10 bits continuously drive"| LEDOUT
    LEDOUT --> LEDCHANGE
```

The diagram separates two responsibilities that are easy to confuse.
`rv_memory_subsystem` is the top-level integration shell: it selects the CPU or
permitted debug request and connects the shared load/store path to the memory
implementations. Its `u_rv_ls` instance performs the region decode, derives the
region-local word index from the byte address, positions store data in the
addressed byte lanes, generates the corresponding byte enables, and fans the
shaped request out to DMEM, MMIO, IMEM, or the VGA windows. On a LOAD, the
selected implementation returns a complete 32-bit word to `rv_ls`; `rv_ls`
then extracts the requested byte, halfword, or word and applies the required
sign or zero extension before the formatted result continues to `rv_wb`.
`rv_mmio` is downstream of the region routing and decodes individual register
offsets only after the request has been identified as MMIO.

### Module Roles

| Module or endpoint | Role in an access |
| --- | --- |
| `rv_exe` | Adds `rs1` and the decoded immediate to form the effective address. It also carries the forwarded `rs2` value used as store data into Q103H. |
| `rv_ma` | Builds the Q103H `t_core2mem_req`: `cmd`, byte address, store data, width-relative byte enables, and load signedness. It also stages the request into Q104H for the retire record. |
| `rv_memory_subsystem` | Selects the core request or a permitted halted-debug request and integrates `rv_ls`, the RAMs, and `rv_mmio`. It returns the selected Q104H response to the CPU. |
| `rv_ls` | Uses `mem_region_from_addr` to select one region, derives the target word index from the byte address, positions store data in the addressed byte lanes, generates byte enables, selects the Q104H read word, and extracts and sign- or zero-extends load data. |
| `rv_dmem_ram` | Owns DMEM storage. On the active clock edge it updates only the Q103H byte lanes enabled by a store, and it registers a complete 32-bit read word for a Q104H load response. |
| `rv_mmio` | Decodes offsets within the MMIO aperture, merges partial writes, owns `t_mmio_regs`, and mirrors register state to the FPGA outputs. |
| LED register | A write to `MMIO_LEDR_OFFSET` updates `mmio_regs.ledr`; its low ten bits continuously drive `fpga_outputs.ledr`. |
| `rv_wb` | Selects `dmem_rd_data_Q104H` for `WB_SEL_MEM`, writes a completed LOAD value to `rd`, and publishes the committed memory effect. A STORE publishes its memory effect but does not write `rd`. |

### LOAD From DMEM

1. `rv_exe` calculates the effective address and registers it as
   `alu_out_Q103H`.
2. `rv_ma` creates a `MEM_CMD_READ` request using the decoded access width and
   signedness.
3. `rv_memory_subsystem` passes the active core request to `rv_ls`. `rv_ls`
   recognizes the DMEM address, creates `dmem_req_Q103H`, and leaves the other
   region requests inactive.
4. `rv_dmem_ram` returns the complete addressed 32-bit word in Q104H. The
   response returns through `rv_ls`, which selects that word, extracts the
   requested byte, halfword, or word, and applies the requested sign or zero
   extension.
5. The subsystem returns the result as `dmem_rd_data_Q104H`. `rv_wb` selects it
   for `WB_SEL_MEM` and writes it to `rd` when the instruction commits.

### STORE To DMEM

1. `rv_exe` calculates the effective address and forwards the `rs2` store value
   as `dmem_wr_data_Q103H`.
2. `rv_ma` creates a `MEM_CMD_WRITE` request with the decoded access width.
3. `rv_ls` recognizes the DMEM address, derives the target word index, shifts
   the width-relative byte enable according to `address[1:0]`, positions the
   write data in the addressed byte lanes, and sends only `dmem_req_Q103H` to
   `rv_dmem_ram`.
4. On the active clock edge, `rv_dmem_ram` updates only the enabled byte lanes.
   It does not send a STORE result outward. The instruction later commits a
   memory-write effect through `rv_wb`; it does not write a destination
   register.

### STORE To The FPGA LED Register

1. `rv_exe` and `rv_ma` prepare the same kind of STORE request used for DMEM.
   The difference is its effective address: the LED address lies in the MMIO
   aperture at `FROG_MMIO_BASE_ADDR + MMIO_LEDR_OFFSET`. The offset identifies
   the register within MMIO; by itself it is not the complete effective address.
2. `rv_ls` recognizes the MMIO region, derives the local word index, positions
   the write data, and generates the byte enables in `mmio_req_Q103H` rather
   than asserting `dmem_req_Q103H`.
3. `rv_mmio` converts the region-local word index back to a byte offset. When
   that offset is `MMIO_LEDR_OFFSET`, it merges the enabled lanes into
   `mmio_regs.ledr` on the active clock edge and applies the `0x0000_03ff` LED
   write mask.
4. `fpga_outputs.ledr` continuously reflects `mmio_regs.ledr[9:0]`, so the
   FPGA-facing LED output changes after the register update. This contract does
   not by itself claim a connection to the physical DE10-Lite LED pins. The
   MMIO request does not reach `rv_dmem_ram`, so no DMEM write occurs.

### Memory-Map Sources

The region-map seed is
[`cfg/memory_map.yaml`](https://github.com/amichai-bd/frog-bui/blob/main/cfg/memory_map.yaml).
The [system architecture](../../../project/system-architecture.md) names the
region ownership. The RTL mirror, region decoder, and MMIO offsets live in
[`rv_pkg.sv`](https://github.com/amichai-bd/frog-bui/blob/main/src/rtl/rv_cpu/rv_pkg.sv),
and software consumes the matching definitions through
[`memory_map.h`](https://github.com/amichai-bd/frog-bui/blob/main/src/sw/include/frog/memory_map.h).
The directed memory smoke configuration records the applicable DV boundary in
[`memory-subsystem.dv.json`](https://github.com/amichai-bd/frog-bui/blob/main/src/dv/rv_cpu/smoke/memory-subsystem.dv.json).

At the time of this specification, DMEM begins at `0x1000_0000`, MMIO begins at
`0x2000_0000`, and the LED register offset is `0x38`, giving LED address
`0x2000_0038`. These values are explanatory, not a second source of truth. Any
concrete address in documentation must remain aligned with configuration, RTL,
the software header, architecture documentation, and DV expectations.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_memory_subsystem` | CPU IMEM request, core DMEM request + ready, debug request, FPGA inputs; emits instruction, load data, debug response, FPGA outputs, MMIO regs. | Top-level fanout for IMEM, DMEM, MMIO, VGA text/font decode, and debug accesses. Core and debug share one `rv_ls` path; debug wins only while the CPU is halted. | Response/debug tracking flops use `DFF_RST_EN`. | One selected region per request, known response when valid, no core/debug collision. | Memory-map constants, `t_core2mem_req`, `t_debug_mem_req`, `t_fpga_inputs`. | Memory scoreboard sees load/store response and debug load visibility. | UART/debug controller #22-#23; VGA storage #24. |
| `rv_imem` | Word address, fetch read enable, Q103H `t_mem_word_req`, instruction and Q104H data-word outputs. | Combinational fetch read into Q101H; registered data-side read in Q104H; accepts debug/image-load writes. | Memory-inference `always` exception for the array; data read registered. | Address in range when enabled; instruction known after reset. | `FROG_IMEM_*`, `t_mem_word_req`. | Software-image and instruction-fetch tests. | Image artifacts #19. |
| `rv_dmem_ram` | Q103H `t_mem_word_req`; Q104H read word. | Owns data-memory storage with byte-lane write enables. | Memory-inference `always` exception; registered read. | Byte enable legal, word index in range. | `FROG_DMEM_*`, `t_mem_word_req`. | Load/store directed tests and debug memory checks. | Issue #15 strengthens coverage. |
| `rv_ls` | Core/debug `t_core2mem_req`, region read words; emits per-region `t_mem_word_req` and `t_core2mem_resp`. | Decodes one access into exactly one memory-map region, positions byte lanes, and extracts/sign-extends the Q104H read word. | Region/access/response flops use `DFF_RST_EN`. | Exactly one region or error; no core write to IMEM; known read data when valid. | `t_core2mem_req`, `t_mem_region`, `mem_region_from_addr`, `mmio_*` helpers. | Memory/MMIO side effects represented in retire trace. | VGA storage behind decoded windows #24. |
| `rv_mmio` | `t_mem_word_req`, FPGA inputs; emits Q104H read word, FPGA outputs, `t_mmio_regs`. | Owns MMIO registers and board-visible I/O mirror. UART/PS2/VGA status windows that are not yet implemented read as zero and ignore writes. | Registers use `DFF_RST_VAL` with `MMIO_REGS_RESET_VALUE`; read response uses `DFF_RST_EN`. | Read-only input writes ignored; known register state. | `t_mmio_regs`, `t_fpga_inputs`, `t_fpga_outputs`, `MMIO_*_OFFSET`. | MMIO tests and software-driven board-state checks. | Issues #21, #22, #24, #27 fill deferred registers. |
| `rv_uart_debug_ctrl` | Debug memory request/response, CPU halt ack, halt request, PC reset. | Bridges UART/debug memory operations to CPU halt/reset and debug memory transactions. | Request/response state uses macros; UART packet behavior belongs to `MAS_uart.md`. | No debug reset without halt protocol, known status response. | `t_debug_mem_req`, `t_debug_mem_resp`. | Debug load/reset smoke and later UART CLI tests. | Issues #22-#23. |

## VGA Relationship

VGA text/font memories are memory-map regions owned by this subsystem for CPU
and debug access. Pixel scanout, timing, font lookup, and visible output
behavior are owned by `wiki/src/rtl/MAS/MAS_vga.md`. Until issue #24, `rv_ls`
decodes those windows and `rv_memory_subsystem` returns zero read data.

## Software Image Loading

IMEM, DMEM, VGA text, and VGA font initialization must remain compatible with
builder-owned software image artifacts. Generated image outputs stay in
`workdir/` and are not source.
