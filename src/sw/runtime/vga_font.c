#include <frog/vga_font.h>

_Static_assert(FROG_VGA_FONT_BYTES == FROG_VGA_FONT_SIZE,
               "VGA font layout must fill the mapped region");

static volatile uint8_t *frog_vga_font_bytes(void)
{
    return (volatile uint8_t *)(uintptr_t)FROG_VGA_FONT_BASE;
}

bool frog_vga_font_read_row(size_t codepoint, size_t row, uint8_t *pixels)
{
    if (codepoint >= FROG_VGA_FONT_GLYPHS || row >= FROG_VGA_GLYPH_HEIGHT ||
        pixels == NULL) {
        return false;
    }

    *pixels = frog_vga_font_bytes()[codepoint * FROG_VGA_GLYPH_HEIGHT + row];
    return true;
}

bool frog_vga_font_write_row(size_t codepoint, size_t row, uint8_t pixels)
{
    if (codepoint >= FROG_VGA_FONT_GLYPHS || row >= FROG_VGA_GLYPH_HEIGHT) {
        return false;
    }

    frog_vga_font_bytes()[codepoint * FROG_VGA_GLYPH_HEIGHT + row] = pixels;
    return true;
}

bool frog_vga_font_write_glyph(
    size_t codepoint,
    const uint8_t rows[FROG_VGA_GLYPH_HEIGHT]
)
{
    volatile uint8_t *destination;
    size_t row;

    if (codepoint >= FROG_VGA_FONT_GLYPHS || rows == NULL) {
        return false;
    }

    destination = &frog_vga_font_bytes()[codepoint * FROG_VGA_GLYPH_HEIGHT];
    for (row = 0u; row < FROG_VGA_GLYPH_HEIGHT; ++row) {
        destination[row] = rows[row];
    }
    return true;
}
