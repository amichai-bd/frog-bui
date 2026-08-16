# VGA

The VGA subsystem implements a software-writable 80x30 text display at
640x480. It owns two 4096-byte dual-clock memories, 8x16 glyph lookup, 25 MHz
raster timing, a frame-stable global color pair, and synchronized status.

## Scope And Ownership

`rv_vga_subsystem` is instantiated by `rv_memory_subsystem`. The CPU/debug
domain uses `clk`/`rst`; raster generation uses `clk_25MHz`/`rst_25MHz`. The subsystem owns
storage and scanout, but not the later DE10-Lite PLL/top-level pin binding,
application display library, or hardware acceptance.

The source-of-truth addresses, dimensions, timing, status bits, and pixel clock
are in `cfg/memory_map.yaml` and generated into `rv_pkg.sv`:

| Contract | Value |
| --- | --- |
| Text memory | `FROG_VGA_TEXT_BASE_ADDR`, 4096 bytes |
| Font memory | `FROG_VGA_FONT_BASE_ADDR`, 4096 bytes |
| Visible text | 80 columns x 30 rows, one byte per cell |
| Font layout | 256 character codes x 16 rows, one 8-pixel byte per row |
| Visible raster | 640 x 480 pixels |
| Total raster | 800 x 525 clocks |
| Pixel clock | 25 MHz |
| Sync polarity | Horizontal and vertical sync active low |

Text bytes are direct glyph indices. There is no per-cell attribute byte;
`VGA_TEXT_COLOR` supplies one global foreground/background pair.

## Raster Timing

`rv_vga_sync_gen` increments horizontal position `0..799`, then vertical
position `0..524`. The timing intervals are:

| Axis | Visible | Front porch | Sync | Back porch |
| --- | --- | --- | --- | --- |
| Horizontal | 0-639 | 640-655 | 656-751 | 752-799 |
| Vertical | 0-479 | 480-489 | 490-491 | 492-524 |

`visible` is true only in the 640x480 rectangle. `hblank` and `vblank` report
their respective non-visible intervals. RGB is forced to zero outside
`visible`; sync continues through blanking.

## Pixel Pipeline

The memories have synchronous pixel-domain read ports, so the graphics engine
uses a two-read pipeline:

1. Convert the visible coordinate to `cell = (y >> 4) * 80 + (x >> 3)` and
   request one text byte.
2. Combine that character with `glyph_row = y[3:0]` and request font byte
   `character * 16 + glyph_row`.
3. Select bit `x[2:0]` from the returned bit-0-leftmost font row, then select
   the global foreground or background color.

Coordinates, visibility, and sync are delayed with the memory requests so the
emitted pixel and timing signals describe the same raster position.

## Color Contract

`VGA_TEXT_COLOR[7:4]` is the foreground IRGB index and bits `[3:0]` are the
background IRGB index. Reset is `0xf4` (bright white on dark red). IRGB is
expanded to the DE10-Lite 4-bit-per-channel record as follows:

- the intensity bit selects the active level (`0xf` bright, `0xa` normal);
- each R/G/B bit selects either the active level or zero;
- an inactive channel uses `0x5` only when intensity is set, preserving a dim
  gray contribution for the bright palette.

The CPU-domain color register passes through two pixel-domain sampling flops.
The sampled pair becomes active only when the raster wraps to `(0,0)`, so one
frame cannot contain two color configurations. This is the documented
multi-bit stable-register CDC exception; software may write asynchronously,
and a new value may take up to one frame plus synchronization latency to show.

## Memory And CDC Contract

`rv_vga_text_ram` and `rv_vga_font_ram` each expose:

- a CPU-domain 32-bit word port with four byte write enables and registered
  Q104H read data; and
- a pixel-domain byte read port.

Portable simulation uses the shared byte-array dual-clock model. The Quartus
board build selects `frog_quartus_vga_ram`, which maps each 32-bit CPU word to
four byte-lane M9Ks and selects the addressed byte on the synchronous pixel
port. CPU/debug accesses must remain aligned and within the selected 4096-byte
region. Concurrent read/write to the same byte across clock domains is
intentionally device-dependent; software must update content without assuming
a deterministic same-edge collision result. Stable bytes remain visible to
scanout without an additional coherency protocol.

`t_vga_status` originates in the pixel domain. `rv_mmio` synchronizes all three
level bits through two CPU-domain stages before exposing `VGA_STATUS`; no pulse
is crossed.

## Module Contracts

| Module | Interface | Expected Behavior | Flops And State | Assertions | Package Dependencies | DV Hooks | Known Deferrals |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rv_vga_subsystem` | `clk`/`rst`, `clk_25MHz`/`rst_25MHz`, `ready_Q103H`, text/font `t_mem_word_req`, 8-bit color; Q104H text/font words, `t_vga_outputs`, `t_vga_status`. | Integrates both memories, sync generation, and the graphics pipeline without adding response latency. CPU-side memories use `rst`; scanout uses independently synchronized `rst_25MHz`. | No independent state; child modules own all state. | Status known after pixel reset. | VGA constants plus memory, output, and status records from `rv_pkg`. | Top-level DUT in `tb_vga_smoke`; board top supplies the second reset domain. | Quartus clock analysis #32. |
| `rv_graphics_engine` | Pixel clock/reset; coordinates, raw sync/status, synchronous text/font bytes, CPU-domain color; byte addresses plus aligned VGA/status outputs. | Runs the two-read pipeline, maps the selected font bit to IRGB-expanded RGB, blanks RGB outside visibility, and applies color only at frame start. | `glyph_col_Q1H/Q2H`, `glyph_row_Q1H`, `sync_outputs_Q1H/Q2H`, and `sync_status_Q1H/Q2H` reset to zero/idle through `DFF_RST_VAL`. `text_color_meta_Q1H/text_color_sync_Q2H` are the tagged two-flop CDC pair; `active_color_Q3H` resets to `0xf4` and `next_active_color_Q3H` is its documented next-state term. | Text/font addresses in range and outputs known. | Grid/glyph/memory constants, reset color, `t_vga_color`, `t_vga_outputs`, `t_vga_status`, and `vga_color_from_index`. | Foreground/background pixel checks and blanking/timing observation. | Display library/demo #25/#26. |
| `rv_vga_sync_gen` | Pixel clock and synchronous pixel-domain reset; coordinates, raw VGA sync record, and status record. | Counts `0..799` by `0..524`, generates active-low sync, and derives visible/hblank/vblank combinationally. | `pixel_x`/`pixel_y` reset to zero with `DFF_RST_VAL`; `next_pixel_x`/`next_pixel_y` wrap at the declared totals. No enable or flush. | Counters in range and outputs known. | Horizontal/vertical timing constants plus VGA records from `rv_pkg`. | HS/VS boundary checks and internal coordinate wait hook in `tb_vga_smoke`. | Vendor clock materialization #32. |
| `rv_vga_text_mem_wrap` | `clk`/`rst`, `clk_25MHz`/`rst_25MHz`, Q103H ready and `t_mem_word_req`, pixel byte address; Q104H word and character byte. | Truncates the region-local word index to the 1024-word RAM and directly connects its response/pixel ports. | No independent state. | Request record known. | VGA index widths, `t_mem_word_req`, and `RV_XLEN`. | Full/partial/top-word text accesses in `tb_vga_smoke`. | None. |
| `rv_vga_text_ram` | CPU word read/write port with four lanes and ready on `clk`/`rst`; pixel byte read port on `clk_25MHz`/`rst_25MHz`. | Stores 4096 bytes, applies CPU byte writes, advances the Q104H read only with ready, and performs synchronous pixel reads. | No RTL array initialization: builder/MIF loading or the testbench owns contents. Tagged direct CPU/pixel RAM ports and the response register are the dual-clock inference exception. CPU and pixel outputs use their own reset domain; Q104H holds while ready is low. | CPU word and pixel byte addresses in range; a write has at least one lane. | VGA text size/index constants, `RV_XLEN`, and byte-enable constants. | Testbench-owned initialization plus read/write/partial/top-word checks and pixel character lookup. | FPGA MIF binding/reload #33. |
| `rv_vga_font_mem_wrap` | `clk`/`rst`, `clk_25MHz`/`rst_25MHz`, Q103H ready and `t_mem_word_req`, pixel byte address; Q104H word and font-row byte. | Truncates the region-local word index to the 1024-word RAM and directly connects its response/pixel ports. | No independent state. | Request record known. | VGA index widths, `t_mem_word_req`, and `RV_XLEN`. | Full/top-word font accesses and glyph lookup in `tb_vga_smoke`. | None. |
| `rv_vga_font_ram` | CPU word read/write port with four lanes and ready on `clk`/`rst`; pixel byte read port on `clk_25MHz`/`rst_25MHz`. | Stores 4096 bytes, applies CPU byte writes, advances the Q104H read only with ready, and performs synchronous glyph-row reads. | No RTL array initialization: builder/MIF loading or the testbench owns contents. Tagged direct CPU/pixel RAM ports and the response register are the dual-clock inference exception. CPU and pixel outputs use their own reset domain; Q104H holds while ready is low. | CPU word and pixel byte addresses in range; a write has at least one lane. | VGA font size/index constants, `RV_XLEN`, and byte-enable constants. | Testbench-owned initialization plus full/partial/top-word checks and one set/clear glyph-row lookup. | FPGA MIF binding/reload #33. |

## MMIO Status

At `MMIO_VGA_STATUS_OFFSET`, reserved bits read zero and writes are ignored:

| Bit | Meaning |
| --- | --- |
| 0 | Visible pixel interval |
| 1 | Horizontal blank interval |
| 2 | Vertical blank interval |

`VGA_TEXT_COLOR` is independently verified as an 8-bit masked RW register.

## DV And Builder Hooks

Builder action `-vga_smoke` compiles `tb_vga_smoke.sv` and must prove:

- full-word and partial-byte text/font writes read back correctly;
- a bit-0-leftmost asymmetric row uses foreground and its next clear pixel uses
  background;
- horizontal and vertical sync transition at their specified intervals; and
- raster status reaches the CPU-domain MMIO register after synchronization.

The level1 `vga-pixel-soc-software` selector additionally executes the generated
program through the CPU and observes selected foreground/background/blank
pixels, complete active-low sync widths, and CPU-domain status. Its sanctioned
test adapter may initialize/inspect the existing RAM arrays during reset; this
is a DV hook only and does not change VGA RTL, reset, scanout, or FPGA behavior.

The level-0 regression includes `vga-display-smoke`. FPGA synthesis/full
compile, MIF reload, programming, and board measurements remain builder-owned
self-hosted actions.

## Known Deferrals

- #25: software display library.
- #26: display demo.
- #33: post-fit memory-node discovery, MIF reload compatibility, and reload optimization.
- #34: safe board programming.
- #47: physical VGA acceptance and demonstration evidence.


## Canonical Configuration Boundary

The values in the tables are explanatory snapshots of `registers.vga` and the
VGA regions in the canonical YAML. Capacity and timing sums are validated, and
`-memory_map_check` rejects a stale RTL/C/linker consumer. Pixel pipeline,
frame-boundary color behavior, CDC, and RAM semantics remain behavior-owned by
this MAS. Issue #33 may consume canonical image-region metadata but must not
create VGA reload addresses.
