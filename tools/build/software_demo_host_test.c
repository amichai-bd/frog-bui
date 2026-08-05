#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <frog/memory_map.h>

static uint32_t mmio_words[FROG_UART_DEBUG_SIZE / sizeof(uint32_t)];
static uint8_t text_bytes[FROG_VGA_TEXT_SIZE];
static uint8_t font_bytes[FROG_VGA_FONT_SIZE];

#undef FROG_MMIO_BASE
#define FROG_MMIO_BASE ((uintptr_t)mmio_words)
#undef FROG_VGA_TEXT_BASE
#define FROG_VGA_TEXT_BASE ((uintptr_t)text_bytes)
#undef FROG_VGA_FONT_BASE
#define FROG_VGA_FONT_BASE ((uintptr_t)font_bytes)

#include <frog/console_input.h>
#include <frog/keyboard.h>
#include <frog/mmio.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

#include "../../src/sw/runtime/vga_text.c"
#include "../../src/sw/runtime/vga_font.c"
#include "../../src/sw/runtime/keyboard.c"
#include "../../src/sw/runtime/console_input.c"

#define frog_demo_signature frog_mmio_basic_signature
#define main frog_mmio_basic_main
#include "../../src/sw/runtime/mmio_basic.c"
#undef main
#undef frog_demo_signature

#define frog_demo_signature frog_vga_pixel_signature
#define main frog_vga_pixel_smoke_main
#include "../../src/sw/runtime/vga_pixel_smoke.c"
#undef main
#undef frog_demo_signature

#define frog_demo_signature frog_console_demo_signature
#define main frog_console_demo_main
#include "../../src/sw/runtime/console_demo.c"
#undef main
#undef frog_demo_signature

#define CHECK(condition)                                                      \
    do {                                                                      \
        if (!(condition)) {                                                   \
            fprintf(stderr, "check failed at line %d: %s\n",                \
                    __LINE__, #condition);                                    \
            return false;                                                     \
        }                                                                     \
    } while (0)

#define MMIO_WORD(offset) mmio_words[(offset) / sizeof(uint32_t)]

static bool test_mmio_basic(void)
{
    static const uint32_t patterns[6] = {
        0x3fu, 0x06u, 0x5bu, 0x4fu, 0x66u, 0x6du
    };
    size_t display;

    memset(mmio_words, 0, sizeof(mmio_words));
    frog_mmio_basic_signature = 0u;
    CHECK(frog_mmio_basic_main() == 0);
    CHECK(frog_mmio_basic_signature == FROG_MMIO_BASIC_PASS);
    CHECK(MMIO_WORD(FROG_MMIO_LEDR_OFFSET) == 0x155u);
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xf4u);
    for (display = 0u; display < 6u; ++display) {
        CHECK(MMIO_WORD(FROG_MMIO_HEX0_OFFSET + display * 4u) ==
              patterns[display]);
    }
    return true;
}

static bool test_vga_pixel_smoke(void)
{
    memset(mmio_words, 0, sizeof(mmio_words));
    memset(text_bytes, 0, sizeof(text_bytes));
    memset(font_bytes, 0, sizeof(font_bytes));
    frog_vga_pixel_signature = 0u;

    CHECK(frog_vga_pixel_smoke_main() == 0);
    CHECK(frog_vga_pixel_signature == FROG_VGA_PIXEL_PASS);
    CHECK(memcmp(text_bytes, "FROG VGA PIXEL SMOKE", 20u) == 0);
    CHECK(text_bytes[2u * FROG_VGA_TEXT_COLS] == FROG_VGA_DEMO_CODEPOINT);
    CHECK(font_bytes[FROG_VGA_DEMO_CODEPOINT * FROG_VGA_GLYPH_HEIGHT] == 0xffu);
    CHECK(font_bytes[
        FROG_VGA_DEMO_CODEPOINT * FROG_VGA_GLYPH_HEIGHT + 3u
    ] == 0xa5u);
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xf1u);
    return true;
}

static bool test_console_demo(void)
{
    memset(mmio_words, 0, sizeof(mmio_words));
    memset(text_bytes, 0, sizeof(text_bytes));
    frog_console_demo_signature = 0u;

    CHECK(frog_console_demo_main() == 0);
    CHECK(frog_console_demo_signature == FROG_CONSOLE_DEMO_PASS);
    CHECK(memcmp(text_bytes, "FROG CONSOLE", 12u) == 0);
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xe0u);
    return true;
}

int main(void)
{
    if (!test_mmio_basic() ||
        !test_vga_pixel_smoke() ||
        !test_console_demo()) {
        return 1;
    }
    return 0;
}
