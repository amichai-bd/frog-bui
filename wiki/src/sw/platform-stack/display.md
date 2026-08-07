# VGA Text Display Software Contract

## TLDR

Software sees an 80x30 character grid and a 256-entry 8x16 font as two
byte-addressed, writable memory regions. The generated software image owns the
initial bytes; later code may update either region directly.

## Memory Layout

| Region | Address | Layout |
| --- | --- | --- |
| VGA text | `FROG_VGA_TEXT_BASE` | One character-code byte per cell, row-major, 80 columns x 30 rows; bytes 2400-4095 are unused by scanout. |
| VGA font | `FROG_VGA_FONT_BASE` | `character_code * 16 + glyph_row`; each byte is one left-to-right row, bit 7 first. |

Public headers `frog/vga_text.h` and `frog/vga_font.h` own the dimensions and
address helpers. Their runtime functions validate row/column/glyph bounds
before dereferencing the `volatile` hardware storage. The raw address helpers
remain available for code that deliberately owns its own validation.

## Public Display Helpers

`frog_vga_text_read` and `frog_vga_text_write` access one valid cell.
`frog_vga_text_fill` touches the 2400 visible cells only, and
`frog_vga_text_clear` fills those cells with space. The bounded string helper
copies row-major bytes, may cross a row boundary, and stops at NUL or the final
visible cell; it does not interpret control characters, scroll, or own a
cursor.

`frog_vga_font_read_row` and `frog_vga_font_write_row` access one valid glyph
row. `frog_vga_font_write_glyph` copies exactly 16 rows. Invalid bounds or null
buffers are rejected without touching memory. `frog/font_cp437.h` exposes the
packed checked-in asset separately from the writable font-memory API. See
`platform-libraries.md` for the complete public API and self-check contract.

## Initial Assets

`frog_font_cp437_words` is a complete 4096-byte, CP437-indexed asset placed in
`.vga_font`. All 256 glyphs are defined. The C table packs four consecutive
glyph-row bytes into each little-endian `uint32_t`; the extracted section still
follows the byte-addressed layout above. `frog_vga_text_seed.c` places one zero
word in `.vga_text`; the generated MIF fills the remainder with zero. This
guarantees that every selector using the standard linker/source manifest emits
both VGA artifacts.

The checked-in C assets are source. Generated VGA BIN/MIF files and image
manifests belong below `workdir/` and must not be committed.

## Color And Status

`frog_vga_text_color_write(foreground, background)` masks both inputs to IRGB
nibbles and writes foreground in bits `[7:4]`, background in `[3:0]`.
`frog_vga_status_read()` returns only:

| Mask | Meaning |
| --- | --- |
| `FROG_MMIO_VGA_STATUS_VISIBLE_MASK` | Raster is in the visible interval. |
| `FROG_MMIO_VGA_STATUS_HBLANK_MASK` | Raster is horizontally blanked. |
| `FROG_MMIO_VGA_STATUS_VBLANK_MASK` | Raster is vertically blanked. |

Color becomes visible on a frame boundary after CDC synchronization. Status is
also synchronized and therefore is observability state, not a cycle-exact
software timer.

## Generated Image And Loading

The builder extracts `.vga_text` and `.vga_font` into dedicated BIN/MIF pairs
and publishes them under `vga_text` and `vga_font` in
`frog.generated_software_image.v1`. UART manifest loading writes all present
IMEM, DMEM, VGA text, and VGA font explicit words. Direct `--imem`/`--dmem`
inputs remain a legacy two-region convenience and do not initialize display
memory.

## Deferrals

Issue #25 supplies the reusable bounded display library. Issue #26 adds
`vga-pixel-smoke`, `console-demo`, and `fpga-demo` as concrete display users;
their hosted evidence covers host-memory behavior and RISC-V image generation,
not RTL CPU or physical scanout. Cursor/scroll/formatting policy and polished
presentation remain later application work. Board clock/pin integration and
physical display validation remain later FPGA work.
