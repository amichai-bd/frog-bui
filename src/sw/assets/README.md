# assets

Ownership: Software image assets such as fonts and display seeds.

- `frog_font_cp437.c` provides a deterministic 4096-byte, CP437-indexed 8x16
  font image in `.vga_font`. All 256 codepoints are defined. Four consecutive
  glyph rows are packed into each little-endian `uint32_t`, bit 0 is the
  leftmost pixel in each row, and the source
  comments draw every 8-pixel row beside its packed word. The public declaration
  lives in `frog/font_cp437.h`.
- `frog_vga_text_seed.c` guarantees that `.vga_text` exists so every software
  image emits a deterministic VGA text MIF.
- `software_images/` contains the checked-in `c-smoke`, `mmio-basic`,
  `vga-pixel-smoke`, `console-demo`, and `fpga-demo` selector manifests.

Generated BIN/MIF output remains under `workdir/` and is not source. See
`wiki/src/sw/platform-stack/display.md` and
`wiki/src/sw/platform-stack/software-image-artifacts.md`.
