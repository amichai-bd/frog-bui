#ifndef FROG_VGA_FONT_H
#define FROG_VGA_FONT_H

#include <stddef.h>
#include <stdint.h>

#include <frog/memory_map.h>

#define FROG_VGA_GLYPH_WIDTH       8u
#define FROG_VGA_GLYPH_HEIGHT      16u
#define FROG_VGA_FONT_GLYPHS       256u
#define FROG_VGA_FONT_BYTES        (FROG_VGA_FONT_GLYPHS * FROG_VGA_GLYPH_HEIGHT)

extern const uint8_t frog_font_cp437[FROG_VGA_FONT_BYTES];

static inline uintptr_t frog_vga_font_row_address(uint8_t codepoint, size_t row)
{
    return (uintptr_t)FROG_VGA_FONT_BASE +
           (size_t)codepoint * FROG_VGA_GLYPH_HEIGHT + row;
}

#endif /* FROG_VGA_FONT_H */
