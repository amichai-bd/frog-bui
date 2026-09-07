# Memory Subsystem

This page defines the grouped memory subsystem contract for instruction memory, data memory, MMIO, VGA text/font windows, UART/host memory access, and platform-facing state.

Use this page before implementing or reviewing the related RTL module or subsystem. Focus on the contract shape: purpose, interface, expected behavior, state, assertions, package dependencies, DV hooks, and known deferrals.



## Purpose

The memory subsystem owns address decoding and memory-visible side effects. It
does not own CPU instruction semantics or VGA scanout internals.

## Address Map

The enforceable source of truth is `cfg/memory_map.yaml`. Named architecture
ownership lives in `wiki/project/system-architecture.md`. `rv_pkg.sv` and
`src/sw/include/frog/memory_map.h` are consumers; do not invent a second map in
MAS text.

| Region | Package Constant | Contract |
| --- | --- | --- |
| IMEM | `FROG_IMEM_BASE_ADDR`, `FROG_IMEM_SIZE_BYTES` | CPU instruction fetch and host/image-load path. Fetch read is combinational. |
| DMEM | `FROG_DMEM_BASE_ADDR`, `FROG_DMEM_SIZE_BYTES` | CPU load/store data memory and debug load path. |
| MMIO | `FROG_MMIO_BASE_ADDR`, `FROG_MMIO_SIZE_BYTES` | Platform control/status aperture owned by `rv_mmio`. |
| UART application input | `FROG_UART_CTRL_BASE_ADDR`, `FROG_UART_CTRL_SIZE_BYTES` | CPU-visible input FIFO registers at offsets `0x00`-`0x0c`; `0x10`-`0x14` remain reserved. Host/control and application input share the packet endpoint, while host memory uses its typed bridge rather than CPU MMIO. |
| VGA text | `FROG_VGA_TEXT_BASE_ADDR`, `FROG_VGA_TEXT_SIZE_BYTES` | Decoded by `rv_ls`; storage and CPU/host response are owned by `rv_vga_subsystem`. |
| VGA font | `FROG_VGA_FONT_BASE_ADDR`, `FROG_VGA_FONT_SIZE_BYTES` | Decoded by `rv_ls`; storage and CPU/host response are owned by `rv_vga_subsystem`. |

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

## CPU Memory-Access And MMIO Routing

A CPU LOAD or STORE does not select RAM or an FPGA peripheral by instruction
type alone. `rv_exe` calculates the effective byte address from `rs1 + imm`, and
that address determines which memory-map region receives the request. The
following diagram shows the three representative paths implemented today.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 100, "rankSpacing": 80, "curve": "basis", "subGraphTitleMargin": {"bottom": 30}}}}%%
flowchart TD
    A["LOAD / STORE request"]
    B["rv_exe<br/>Calculate effective address"]
    C["rv_ma<br/>Build and forward the memory request"]

    A --> B --> C

    subgraph MEM[" "]
        ENTRY["rv_memory_subsystem"]
        D["rv_ls<br/>Derive target word index,<br/>position write data,<br/>and generate byte-enable signals"]

        E["rv_dmem_ram"]
        F["rv_mmio"]
        G["LED MMIO register"]
        LOAD_PATH["DMEM LOAD request"]
        STORE_PATH["DMEM STORE request"]
        RETURN_PATH["32-bit LOAD read word"]
        MMIO_PATH["MMIO address"]
        LED_PATH["LED MMIO address"]

        D --- LOAD_PATH --> E
        D --- STORE_PATH --> E
        E --- RETURN_PATH --> D
        D --- MMIO_PATH --> F
        F --- LED_PATH --> G
    end

    C --- ENTRY --> D

    WB_PATH["Formatted LOAD data"]
    D --- WB_PATH --> H["LOAD data<br/>rv_wb writes rd"]
    G --> J["FPGA-facing LED output changes"]

    style ENTRY fill:none,stroke:none
    style LOAD_PATH fill:none,stroke:none
    style STORE_PATH fill:none,stroke:none
    style RETURN_PATH fill:none,stroke:none
    style MMIO_PATH fill:none,stroke:none
    style LED_PATH fill:none,stroke:none
    style WB_PATH fill:none,stroke:none
```

The diagram separates two responsibilities that are easy to confuse.
`rv_memory_subsystem` is the top-level integration shell: it independently
shapes the CPU fetch/load/store path and the UART host peek/poke path. Its CPU
and host `rv_ls` instances perform region decode and fan shaped requests out to
DMEM, MMIO, IMEM, or the VGA windows. `rv_mmio`
is downstream of that region routing and decodes individual register offsets
only after the request has been identified as MMIO.

### Module Roles

| Module or endpoint | Role in an access |
| --- | --- |
| `rv_exe` | Adds `rs1` and the decoded immediate to form the effective address. It also carries the forwarded `rs2` value used as store data into Q103H. |
| `rv_ma` | Builds the Q103H `t_core2mem_req`: `cmd`, byte address, store data, width-relative byte enables, and load signedness. It also stages the request into Q104H for the retire record. |
| `rv_memory_subsystem` | Integrates independent CPU and host request paths through `rv_ls`, the RAMs, and `rv_mmio`. It returns separate Q104H responses without globally halting the CPU. |
| `rv_ls` | Uses `mem_region_from_addr` to select one region, converts the request into a region-local `t_mem_word_req`, positions store byte lanes, selects the Q104H read word, and extracts/sign-extends load data. |
| `rv_dmem_ram` | Owns DMEM storage. It applies the Q103H lane write enables for stores and registers a read word for Q104H loads. |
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
4. `rv_dmem_ram` registers the addressed word for Q104H. `rv_ls` selects that
   word, extracts the addressed byte or halfword when required, and applies the
   requested sign or zero extension.
5. The subsystem returns the result as `dmem_rd_data_Q104H`. `rv_wb` selects it
   for `WB_SEL_MEM` and writes it to `rd` when the instruction commits.

### STORE To DMEM

1. `rv_exe` calculates the effective address and forwards the `rs2` store value
   as `dmem_wr_data_Q103H`.
2. `rv_ma` creates a `MEM_CMD_WRITE` request with the decoded access width.
3. `rv_ls` recognizes the DMEM address, shifts the width-relative byte enable
   according to `address[1:0]`, positions the write data, and asserts only
   `dmem_req_Q103H`.
4. `rv_dmem_ram` updates the enabled byte lanes. The instruction later commits
   a memory-write effect through `rv_wb`; it does not write a destination
   register.

### STORE To The FPGA LED Register

1. `rv_exe` and `rv_ma` prepare the same kind of STORE request used for DMEM.
   The difference is its effective address: the LED address lies in the MMIO
   aperture at `FROG_MMIO_BASE_ADDR + MMIO_LEDR_OFFSET`. The offset identifies
   the register within MMIO; by itself it is not the complete effective address.
2. `rv_ls` recognizes the MMIO region and asserts `mmio_req_Q103H` rather than
   `dmem_req_Q103H`.
3. `rv_mmio` converts the region-local word index back to a byte offset. When
   that offset is `MMIO_LEDR_OFFSET`, it merges the enabled lanes into
   `mmio_regs.ledr`.
4. `fpga_outputs.ledr` continuously reflects `mmio_regs.ledr[9:0]`, so the
   FPGA-facing LED output changes after the register update. No RAM write occurs.

### Memory-Map Sources

The canonical region/register model is
[`cfg/memory_map.yaml`](https://github.com/amichai-bd/frog-bui/blob/main/cfg/memory_map.yaml),
validated and generated as specified by `wiki/cfg/memory-map.md`.
The [system architecture](../../../project/system-architecture.md) names the
region ownership. The generated RTL constants and MMIO offsets live in
[`rv_pkg.sv`](https://github.com/amichai-bd/frog-bui/blob/main/src/rtl/rv_cpu/rv_pkg.sv),
while its hand-written region decoder consumes those constants, and software
consumes the matching definitions through
[`memory_map.h`](https://github.com/amichai-bd/frog-bui/blob/main/src/sw/include/frog/memory_map.h).
The directed memory smoke configuration records the applicable DV boundary in
[`memory-subsystem.dv.json`](https://github.com/amichai-bd/frog-bui/blob/main/src/dv/rv_cpu/smoke/memory-subsystem.dv.json).

Concrete values shown in examples are explanatory only. `-memory_map_check`
proves the generated package/header/linker consumers match the YAML; DV and
software must consume named constants or canonical region metadata rather than
repeating those examples.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_memory_subsystem` | CPU fetch/load/store requests, typed `host_mem_req/ready/resp`, FPGA inputs, packet application-input request/response, and both clock/reset domains. | CPU and host use separate `rv_ls` shaping paths. DMEM and MMIO accept parallel accesses. IMEM data and VGA CPU-side ports backpressure only a colliding host request; CPU traffic is never dropped or globally halted. | Both `rv_ls` instances own their Q104H context. VGA, PS2, and application-input state remain child-owned. | Known request/response state, exactly one region per requester, no accepted shared-port collision, and known platform outputs. | Memory-map constants plus core/host/FPGA/VGA/PS2/UART records. | `-uart_host_smoke` covers handshake; `-vga_smoke` covers parallel/delayed CPU-host accesses and display behavior. | Atomic snapshots and non-destructive volatile MMIO peeks are not provided. |
| `rv_imem` | Fetch port plus CPU and host Q103H word requests; instruction, CPU Q104H, and host-word outputs. | Fetch remains independent. CPU data and host access serialize on the second physical port; host/image writes are permitted. | Portable RAM inference and Quartus dual-port M9K preserve existing fetch timing. | Enabled addresses in range; instruction known when fetch is enabled. | `FROG_IMEM_*`, `t_mem_word_req`. | Software-image, instruction-fetch, collision, and Quartus timing tests. | None. |
| `rv_dmem_ram` | CPU and host `t_mem_word_req`; separate read words. | Two RAM ports permit concurrent accesses to different words. Same-word requests are serialized before reaching RAM. | Portable two-port inference; Quartus `BIDIR_DUAL_PORT` M9K. | Byte enables legal and indexes in range. | `FROG_DMEM_*`, `t_mem_word_req`. | Parallel and same-word directed checks plus synthesis. | None. |
| `rv_ls` | Core/debug `t_core2mem_req`, region read words; emits per-region `t_mem_word_req` and `t_core2mem_resp`. | Decodes one access into exactly one memory-map region, positions byte lanes, and extracts/sign-extends the Q104H read word. | Region/access/response flops use `DFF_RST_EN`. | Exactly one region or error; no core write to IMEM; known read data when valid. | `t_core2mem_req`, `t_mem_region`, `mem_region_from_addr`, `mmio_*` helpers. | Memory/MMIO/VGA side effects represented in retire trace. | None for VGA decode. |
| `rv_mmio` | `t_mem_word_req`, FPGA inputs, VGA/PS2/application-input status; emits Q104H read word, FPGA outputs, board registers, and typed PS2/input side effects. | Owns the register table below. Application-input pops and control writes assert only for accepted Q103H accesses and byte lane zero. | Registers use `DFF_RST_VAL`; read response uses `DFF_RST_EN`; VGA status uses its documented synchronizer. | Read-only writes ignored; known state; Q104H stable while held; held PS2/input requests have no side effects. | FPGA/VGA/PS2/input records and generated `MMIO_*` constants. | `-mmio_smoke` covers application-input accepted-access decode; device smokes cover connected behavior. | None for the implemented table. |
| `rv_uart_host_ctrl` | Typed UART host request/response, `host_mem_req/ready/resp`, CPU halt ack/request, and PC-reset pulse. | Peek/poke and transfer beats use ready/valid while the CPU runs. Halt/resume remain explicit controls; reset-PC alone requires halt acknowledgement. | State, active request, response, halt request, and one-cycle PC-reset pulse use `DFF_RST*`. | Waiting host request stable; exactly one accepted memory beat; no PC reset without halt. | `uart_ctrl_pkg::t_uart_ctrl_host_*`, `t_host_mem_req`, `t_host_mem_resp`. | `-uart_host_smoke` covers live access, backpressure, halt, and reset-PC. | None. |

## Board MMIO Register Contract

All registers are naturally aligned 32-bit words at `FROG_MMIO_BASE_ADDR +
offset`. Reads return zero in reserved bits. Byte/halfword stores use the
positioned lane enables supplied by `rv_ls`; implemented writable fields retain
untouched lanes and then apply the field mask. Reset is synchronous active-high.

| Offset | Register | Access | Reset | Implemented field / behavior |
| --- | --- | --- | --- | --- |
| `0x00` | `UART_STATUS` | RO | `0` | Bit 0 input ready, bit 2 input full, bits `[8:4]` input count, and bit 9 sticky rejected-packet overflow. Other bits read zero. |
| `0x04` | `UART_CONTROL` | WO/W1P | `0` | Bit 0 clears RX FIFO; bit 1 clears sticky errors. Reads return zero. |
| `0x08` | `UART_RX_DATA` | RO, pop-on-read | `0` | Oldest byte in `[7:0]`; one accepted ready read pops it. Empty reads return zero without a pop. |
| `0x0c` | `UART_TX_DATA` | reserved | `0` | Reads return zero and writes are ignored; CPU output uses the display/console abstraction. |
| `0x10`-`0x14` | reserved debug words | reserved | `0` | Read zero and ignore writes. Packet debug does not use CPU MMIO. |
| `0x20`-`0x34` | `HEX0`-`HEX5` | RW | `0` | Bits `[7:0]` drive the six seven-segment outputs. |
| `0x38` | `LEDR` | RW | `0` | Bits `[9:0]` drive the red LEDs. |
| `0x3c` | `SW` | RO | live | Bits `[9:0]` sample switches; writes are ignored. |
| `0x40` | `KEY` | RO | live | Bits `[1:0]` sample keys without polarity conversion; writes are ignored. |
| `0x44` | `VGA_TEXT_COLOR` | RW | `0x000000f4` | Foreground IRGB `[7:4]`, background IRGB `[3:0]`; reserved bits read zero. |
| `0x48` | `VGA_STATUS` | RO | `0` | Bit 0 visible, bit 1 horizontal blank, bit 2 vertical blank; pixel-domain state is synchronized before read, and writes are ignored. |
| `0x4c` | `PS2_DATA` | RO, pop-on-read | `0` | Bits `[7:0]` scan code, bit 8 parity error, bit 9 frame error. An accepted valid read returns/pops the oldest entry; an empty read returns zero. Writes are ignored. |
| `0x50` | `PS2_STATUS` | RO | `0x00000002` | Bit 0 valid, bit 1 empty, bit 2 full, bits `[6:3]` FIFO count, bit 7 overflow seen, bit 8 parity error seen, bit 9 frame error seen, bit 10 aggregate error, bit 11 synchronized clock falling-edge activity seen. Writes are ignored. |
| `0x54` | `PS2_CONTROL` | RW/W1P | `0` | Bit 0 persistent enable; bit 1 write-one clear FIFO; bit 2 write-one clear sticky errors and clock activity. All fields act only on an accepted request; pulse bits read zero. |

Other unmapped offsets read zero and ignore writes.

## UART Application-Input Relationship

`uart_application_input` owns the 16-byte FIFO. The one packet dispatcher
delivers only validated application-input payloads; `rv_mmio` converts accepted
CPU reads/control writes into typed pop and clear pulses. Debug and malformed
packets have no FIFO path. `SW9` has no relationship to this input layer.
Issue #180 interprets accepted bytes as Set-2 only in software and adds no RTL
mux, retry, pacing, terminal mode, or memory-map field.

## PS2 Relationship

`rv_memory_subsystem` connects `t_fpga_inputs.ps2_clk`/`ps2_data` to
`ps2_keyboard`. The wrapper returns typed FIFO status to `rv_mmio`; `rv_mmio`
returns accepted-read pop and accepted-write enable/clear controls. This keeps
asynchronous sampling and FIFO state outside the address decoder while
preserving the same Q103H/Q104H MMIO response timing used by the other
registers. `cfg/memory_map.yaml` records bit 0 as persistent RW, bits 1-2 as
W1P/read-zero, read mask `0x1`, and write mask `0x7`.

The eight-entry FIFO retains complete frames, including per-entry parity/stop
flags. A full FIFO drops the newest event and sets sticky overflow. Disabling
receive abandons only a partial serial frame; queued data and sticky flags
remain software-visible. Detailed receiver and FIFO state are owned by
`wiki/src/rtl/MAS/MAS_ps2.md`.

## VGA Relationship

VGA text/font memories are memory-map regions owned by this subsystem for CPU
and live host access. CPU and host use the same CPU-domain RAM port, so a host
beat waits during a simultaneous CPU VGA access while scanout remains independent.
Pixel scanout, timing, font lookup, and visible output behavior are owned by
`wiki/src/rtl/MAS/MAS_vga.md`.

## Software Image Loading

IMEM, DMEM, VGA text, and VGA font initialization must remain compatible with
builder-owned software image artifacts. Generated image outputs stay in
`workdir/` and are not source.

The level1 SoC software harness is the only sanctioned DV adapter that reaches
the portable IMEM, DMEM, VGA text, and VGA font arrays directly. It holds reset,
poisons every destination, direct-loads and boundary-checks DMEM plus the two
VGA memories from one verified generated manifest, then deasserts reset only
into an explicit halt for the coherent IMEM image load. After signature completion it
halts again and checks the IMEM first/last words plus the untouched poisoned
boundary. Program-specific tests use public debug/MMIO/VGA/PS2 observations and
do not duplicate hierarchy paths. This controlled setup is not an architectural
access or RTL behavior.


### Generation And Drift Policy

`rv_pkg.sv` keeps module behavior and helpers hand-owned around a delimited,
generated parameter block. Run `python tools/build/frog_builder.py
-memory_map_generate -json` after intentional YAML changes and never edit the
block directly. Invalid containment, overlap, offset, mask, field, or generated
drift is a hard config/RTL failure.

## Joystick Input Registers

The canonical map adds `JOYSTICK_X` and `JOYSTICK_Y` at MMIO offsets `0x58`
and `0x5c`. Both return the latest platform-domain 12-bit sample from
`t_fpga_inputs.joystick_x/y`, zero-extended to 32 bits. The generated read masks
are `0x00000fff`. CPU and live host/debug reads use the same values and existing
independent registered response timing. CPU Q104H data holds when
`ready_Q103H` is low. Accepted reads have no side effects; writes with any
byte enables are ignored. Existing load/host shaping handles byte and halfword
accesses. X/Y are independently updated, so a pair of reads is not a coherent
snapshot. The board sampler resets to zero; portable callers drive these input
fields explicitly. No additional MMIO state, UART opcode, or host arbitration
is introduced. After the status word below, offsets starting at `0x64`
remain unmapped until allocated.

`JOYSTICK_STATUS` at offset `0x60` extends this group: bit 0 is the debounced
active-high `t_fpga_inputs.joystick_pressed`; bits 31:1 are zero. Its generated
read mask is 1. It has no read side effect, and all CPU/host byte-lane writes
are ignored. Existing response/hold timing and byte/halfword shaping apply.
The board button conditioner initializes released and requalifies a held input
after reset; non-board callers supply a same-domain pressed level (zero when
absent). There is no sticky event or interrupt and no coupling to the ADC.
