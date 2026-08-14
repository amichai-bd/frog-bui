#ifndef FROG_VGA_FONT_H
#define FROG_VGA_FONT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/memory_map.h>

#define FROG_VGA_GLYPH_WIDTH       8u
#define FROG_VGA_GLYPH_HEIGHT      16u
#define FROG_VGA_FONT_GLYPHS       256u
#define FROG_VGA_FONT_BYTES        (FROG_VGA_FONT_GLYPHS * FROG_VGA_GLYPH_HEIGHT)
#define FROG_VGA_FONT_WORDS        (FROG_VGA_FONT_BYTES / sizeof(uint32_t))
#define FROG_VGA_FONT_SECTION      __attribute__((section(".vga_font"), used, aligned(4)))

static inline uintptr_t frog_vga_font_row_address(size_t codepoint, size_t row)
{
    return (uintptr_t)FROG_VGA_FONT_BASE +
           codepoint * FROG_VGA_GLYPH_HEIGHT + row;
}

bool frog_vga_font_read_row(size_t codepoint, size_t row, uint8_t *pixels);
bool frog_vga_font_write_row(size_t codepoint, size_t row, uint8_t pixels);

// Copy 16 rows into one valid codepoint slot; bit 0 is the leftmost pixel.
bool frog_vga_font_write_glyph(
    size_t codepoint,
    const uint8_t rows[FROG_VGA_GLYPH_HEIGHT]
);

#endif /* FROG_VGA_FONT_H */
