#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/keyboard.h>
#include <frog/ps2.h>
#include <frog/uart.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t index;
} frog_smoke_scancode_source_t;

static bool frog_smoke_read_scancode(void *context, uint8_t *scancode_byte)
{
    frog_smoke_scancode_source_t *source =
        (frog_smoke_scancode_source_t *)context;

    if (source->index >= source->count) {
        return false;
    }
    *scancode_byte = source->bytes[source->index++];
    return true;
}

static uint32_t frog_keyboard_api_smoke(void)
{
    frog_keyboard_state_t keyboard;
    frog_keyboard_event_t event;
    uint32_t errors = 0u;

    frog_keyboard_init(&keyboard);
    if (!frog_keyboard_feed_set2(&keyboard, 0x1cu, &event) ||
        event.ascii != (uint8_t)'a' || !event.pressed) {
        ++errors;
    }
    if (frog_keyboard_feed_set2(&keyboard, 0xf0u, &event) ||
        !frog_keyboard_feed_set2(&keyboard, 0x1cu, &event) ||
        event.pressed || event.ascii != 0u) {
        ++errors;
    }
    if (!frog_keyboard_feed_set2(&keyboard, 0x12u, &event) ||
        !frog_keyboard_feed_set2(&keyboard, 0x1cu, &event) ||
        event.ascii != (uint8_t)'A') {
        ++errors;
    }

    frog_keyboard_init(&keyboard);
    if (!frog_keyboard_feed_set2(&keyboard, 0x58u, &event) ||
        !frog_keyboard_feed_set2(&keyboard, 0x1cu, &event) ||
        event.ascii != (uint8_t)'A' ||
        !frog_keyboard_feed_set2(&keyboard, 0x12u, &event) ||
        !frog_keyboard_feed_set2(&keyboard, 0x1cu, &event) ||
        event.ascii != (uint8_t)'a') {
        ++errors;
    }
    if (frog_keyboard_feed_set2(&keyboard, 0xe0u, &event) ||
        !frog_keyboard_feed_set2(&keyboard, 0x75u, &event) ||
        event.key != FROG_KEY_ARROW_UP || event.ascii != 0u || !event.extended) {
        ++errors;
    }
    if (!frog_keyboard_feed_set2(&keyboard, 0x00u, &event) ||
        event.key != FROG_KEY_UNKNOWN || event.ascii != 0u) {
        ++errors;
    }
    return errors;
}

static uint32_t frog_console_api_smoke(void)
{
    static const uint8_t scancodes[] = {
        0x1cu,
        0xf0u, 0x1cu,
        0x12u, 0x16u,
        0xf0u, 0x16u,
        0xf0u, 0x12u,
        0x32u
    };
    frog_smoke_scancode_source_t source = {
        scancodes,
        sizeof(scancodes) / sizeof(scancodes[0]),
        0u
    };
    frog_console_input_t console;
    char output[2];
    uint32_t errors = 0u;

    frog_console_input_init(&console);
    if (frog_console_input_poll(
            &console,
            frog_smoke_read_scancode,
            &source,
            output,
            sizeof(output)
        ) != 2u || output[0] != 'a' || output[1] != '!' || source.index != 5u) {
        ++errors;
    }
    if (frog_console_input_poll(
            &console,
            frog_smoke_read_scancode,
            &source,
            output,
            sizeof(output)
        ) != 1u || output[0] != 'b') {
        ++errors;
    }
    return errors;
}

static uint32_t frog_display_api_smoke(void)
{
    static const uint8_t test_glyph[FROG_VGA_GLYPH_HEIGHT] = {
        0x00u, 0x18u, 0x24u, 0x42u,
        0x42u, 0x24u, 0x18u, 0x00u,
        0x00u, 0x00u, 0x00u, 0x00u,
        0x00u, 0x00u, 0x00u, 0x00u
    };
    uint8_t original_glyph[FROG_VGA_GLYPH_HEIGHT];
    uint8_t value;
    size_t row;
    uint32_t errors = 0u;

    if (!frog_vga_text_write(0u, 0u, (uint8_t)'F') ||
        frog_vga_text_write_string(0u, 1u, "ROG") != 3u ||
        !frog_vga_text_read(0u, 3u, &value) || value != (uint8_t)'G') {
        ++errors;
    }
    if (frog_vga_text_write(FROG_VGA_TEXT_ROWS, 0u, (uint8_t)'X') ||
        frog_vga_text_read(0u, FROG_VGA_TEXT_COLS, &value)) {
        ++errors;
    }
    if (frog_vga_text_write_string(
            FROG_VGA_TEXT_ROWS - 1u,
            FROG_VGA_TEXT_COLS - 2u,
            "XYZ"
        ) != 2u ||
        !frog_vga_text_read(
            FROG_VGA_TEXT_ROWS - 1u,
            FROG_VGA_TEXT_COLS - 1u,
            &value
        ) || value != (uint8_t)'Y') {
        ++errors;
    }

    for (row = 0u; row < FROG_VGA_GLYPH_HEIGHT; ++row) {
        if (!frog_vga_font_read_row(0u, row, &original_glyph[row])) {
            ++errors;
            return errors;
        }
    }
    if (
        !frog_vga_font_write_row(0u, 0u, 0x5au) ||
        !frog_vga_font_read_row(0u, 0u, &value) || value != 0x5au ||
        !frog_vga_font_write_row(0u, 0u, original_glyph[0])) {
        ++errors;
    }
    if (frog_vga_font_write_row(FROG_VGA_FONT_GLYPHS, 0u, 0u) ||
        frog_vga_font_read_row(0u, FROG_VGA_GLYPH_HEIGHT, &value)) {
        ++errors;
    }
    if (!frog_vga_font_write_glyph(0u, test_glyph) ||
        !frog_vga_font_read_row(0u, 3u, &value) || value != 0x42u ||
        !frog_vga_font_write_glyph(0u, original_glyph)) {
        ++errors;
    }
    return errors;
}

uint32_t frog_platform_api_smoke(void)
{
    (void)frog_uart_status();
    (void)frog_uart_active();
    (void)frog_uart_rx_ready();
    (void)frog_uart_tx_ready();
    frog_uart_clear_rx();
    frog_uart_clear_errors();
    (void)frog_ps2_data_read_raw();
    (void)frog_ps2_status_read_raw();
    (void)frog_ps2_control_read_raw();
    frog_ps2_set_enabled(false);

    return frog_display_api_smoke() +
           frog_keyboard_api_smoke() +
           frog_console_api_smoke();
}
