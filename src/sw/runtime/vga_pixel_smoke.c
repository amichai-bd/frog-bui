#include <stddef.h>
#include <stdint.h>

#include <frog/mmio.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

#define FROG_VGA_PIXEL_PASS      0x56474150u
#define FROG_VGA_DEMO_CODEPOINT  0x01u

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

int main(void)
{
    static const uint8_t demo_glyph[FROG_VGA_GLYPH_HEIGHT] = {
        0xffu, 0x81u, 0xbdu, 0xa5u,
        0xa5u, 0xbdu, 0x81u, 0xffu,
        0xffu, 0x81u, 0xbdu, 0xa5u,
        0xa5u, 0xbdu, 0x81u, 0xffu
    };
    uint8_t value = 0u;
    uint32_t errors = 0u;

    frog_vga_text_clear();
    if (frog_vga_text_write_string(0u, 0u, "FROG VGA PIXEL SMOKE") != 20u) {
        ++errors;
    }
    if (!frog_vga_font_write_glyph(FROG_VGA_DEMO_CODEPOINT, demo_glyph) ||
        !frog_vga_font_read_row(FROG_VGA_DEMO_CODEPOINT, 0u, &value) ||
        value != 0xffu ||
        !frog_vga_font_read_row(FROG_VGA_DEMO_CODEPOINT, 3u, &value) ||
        value != 0xa5u) {
        ++errors;
    }
    if (!frog_vga_text_write(2u, 0u, FROG_VGA_DEMO_CODEPOINT) ||
        !frog_vga_text_read(2u, 0u, &value) ||
        value != FROG_VGA_DEMO_CODEPOINT) {
        ++errors;
    }

    frog_vga_text_color_write(0x0fu, 0x01u);
    if (frog_vga_text_color_read() != 0xf1u) {
        ++errors;
    }

    frog_demo_signature = errors == 0u ?
                          FROG_VGA_PIXEL_PASS :
                          0xbad00000u | (errors & 0x0000ffffu);
    return 0;
}
