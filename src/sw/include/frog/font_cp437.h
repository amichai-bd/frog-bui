#ifndef FROG_FONT_CP437_H
#define FROG_FONT_CP437_H

#include <stdint.h>

#include <frog/vga_font.h>

// Packed little-endian source image for all 256 CP437 glyphs.
extern const uint32_t frog_font_cp437_words[FROG_VGA_FONT_WORDS];

#endif /* FROG_FONT_CP437_H */
