# assets

Ownership: Software image assets such as fonts and display seeds.

- `frog_font_cp437.c` provides a deterministic 4096-byte, CP437-indexed 8x16
  font image in `.vga_font`. Printable ASCII characters are seeded; unlisted
  codepoints are blank.
- `frog_vga_text_seed.c` guarantees that `.vga_text` exists so every software
  image emits a deterministic VGA text MIF.

Generated BIN/MIF output remains under `workdir/` and is not source. See
`wiki/src/sw/platform-stack/display.md` and
`wiki/src/sw/platform-stack/software-image-artifacts.md`.
