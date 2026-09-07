#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <frog/console_input.h>
#include <frog/console_io.h>
#include <frog/keyboard.h>
#include <frog/keyboard_input.h>
#include <frog/stdio.h>
#include <frog/uart.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

typedef struct {
    uint8_t prefix[16];
    uint8_t bytes[FROG_VGA_TEXT_SIZE];
    uint8_t suffix[16];
} guarded_text_memory_t;

typedef struct {
    uint8_t prefix[16];
    uint8_t bytes[FROG_VGA_FONT_SIZE];
    uint8_t suffix[16];
} guarded_font_memory_t;

static guarded_text_memory_t text_memory;
static guarded_font_memory_t font_memory;
static uint32_t mmio_words[FROG_MMIO_SIZE / sizeof(uint32_t)];

#undef FROG_VGA_TEXT_BASE
#define FROG_VGA_TEXT_BASE ((uintptr_t)text_memory.bytes)
#undef FROG_VGA_FONT_BASE
#define FROG_VGA_FONT_BASE ((uintptr_t)font_memory.bytes)
#undef FROG_MMIO_BASE
#define FROG_MMIO_BASE ((uintptr_t)mmio_words)

#include "../../src/sw/runtime/vga_text.c"
#include "../../src/sw/runtime/vga_font.c"
#include "../../src/sw/runtime/keyboard.c"
#include "../../src/sw/runtime/uart.c"
#include "../../src/sw/runtime/keyboard_input.c"
#include "../../src/sw/runtime/console_input.c"
#include "../../src/sw/runtime/console_io.c"
#include "../../src/sw/runtime/stdio.c"
#include "../../src/sw/runtime/stdio_smoke.c"
#include "../../src/sw/runtime/console_io_smoke.c"

#define CHECK(condition)                                                      \
    do {                                                                      \
        if (!(condition)) {                                                   \
            fprintf(stderr, "check failed at line %d: %s\n",                \
                    __LINE__, #condition);                                    \
            return false;                                                     \
        }                                                                     \
    } while (0)

typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t index;
} scancode_source_t;

static bool read_scancode(void *context, uint8_t *scancode)
{
    scancode_source_t *source = (scancode_source_t *)context;

    if (source->index >= source->count) {
        return false;
    }
    *scancode = source->bytes[source->index++];
    return true;
}

static bool guards_equal(const uint8_t *bytes, size_t count, uint8_t expected)
{
    size_t index;

    for (index = 0u; index < count; ++index) {
        if (bytes[index] != expected) {
            return false;
        }
    }
    return true;
}

static bool test_vga_text_boundaries(void)
{
    uint8_t value = 0u;
    size_t index;

    memset(&text_memory, 0xa5, sizeof(text_memory));
    frog_vga_text_fill((uint8_t)'X');
    for (index = 0u; index < FROG_VGA_TEXT_VISIBLE_BYTES; ++index) {
        CHECK(text_memory.bytes[index] == (uint8_t)'X');
    }
    CHECK(guards_equal(
        &text_memory.bytes[FROG_VGA_TEXT_VISIBLE_BYTES],
        FROG_VGA_TEXT_SIZE - FROG_VGA_TEXT_VISIBLE_BYTES,
        0xa5u
    ));

    CHECK(frog_vga_text_write(
        FROG_VGA_TEXT_ROWS - 1u,
        FROG_VGA_TEXT_COLS - 1u,
        (uint8_t)'Z'
    ));
    CHECK(frog_vga_text_read(
        FROG_VGA_TEXT_ROWS - 1u,
        FROG_VGA_TEXT_COLS - 1u,
        &value
    ));
    CHECK(value == (uint8_t)'Z');
    CHECK(!frog_vga_text_write(FROG_VGA_TEXT_ROWS, 0u, 0u));
    CHECK(!frog_vga_text_write(0u, FROG_VGA_TEXT_COLS, 0u));
    CHECK(!frog_vga_text_read(FROG_VGA_TEXT_ROWS, 0u, &value));
    CHECK(!frog_vga_text_read(0u, FROG_VGA_TEXT_COLS, &value));
    CHECK(!frog_vga_text_read(0u, 0u, NULL));
    CHECK(frog_vga_text_write_string(
        FROG_VGA_TEXT_ROWS - 1u,
        FROG_VGA_TEXT_COLS - 2u,
        "ABC"
    ) == 2u);
    CHECK(text_memory.bytes[FROG_VGA_TEXT_VISIBLE_BYTES - 2u] == (uint8_t)'A');
    CHECK(text_memory.bytes[FROG_VGA_TEXT_VISIBLE_BYTES - 1u] == (uint8_t)'B');
    CHECK(frog_vga_text_write_string(FROG_VGA_TEXT_ROWS, 0u, "A") == 0u);
    CHECK(frog_vga_text_write_string(0u, FROG_VGA_TEXT_COLS, "A") == 0u);
    CHECK(frog_vga_text_write_string(0u, 0u, NULL) == 0u);

    frog_vga_text_clear();
    for (index = 0u; index < FROG_VGA_TEXT_VISIBLE_BYTES; ++index) {
        CHECK(text_memory.bytes[index] == (uint8_t)' ');
    }
    CHECK(guards_equal(text_memory.prefix, sizeof(text_memory.prefix), 0xa5u));
    CHECK(guards_equal(text_memory.suffix, sizeof(text_memory.suffix), 0xa5u));
    CHECK(guards_equal(
        &text_memory.bytes[FROG_VGA_TEXT_VISIBLE_BYTES],
        FROG_VGA_TEXT_SIZE - FROG_VGA_TEXT_VISIBLE_BYTES,
        0xa5u
    ));
    return true;
}

static bool test_vga_font_boundaries(void)
{
    uint8_t glyph[FROG_VGA_GLYPH_HEIGHT];
    uint8_t value = 0u;
    size_t row;

    memset(&font_memory, 0xa5, sizeof(font_memory));
    for (row = 0u; row < FROG_VGA_GLYPH_HEIGHT; ++row) {
        glyph[row] = (uint8_t)(row + 1u);
    }

    CHECK(frog_vga_font_write_row(
        FROG_VGA_FONT_GLYPHS - 1u,
        FROG_VGA_GLYPH_HEIGHT - 1u,
        0x5au
    ));
    CHECK(frog_vga_font_read_row(
        FROG_VGA_FONT_GLYPHS - 1u,
        FROG_VGA_GLYPH_HEIGHT - 1u,
        &value
    ));
    CHECK(value == 0x5au);
    CHECK(!frog_vga_font_write_row(FROG_VGA_FONT_GLYPHS, 0u, 0u));
    CHECK(!frog_vga_font_write_row(0u, FROG_VGA_GLYPH_HEIGHT, 0u));
    CHECK(!frog_vga_font_read_row(FROG_VGA_FONT_GLYPHS, 0u, &value));
    CHECK(!frog_vga_font_read_row(0u, FROG_VGA_GLYPH_HEIGHT, &value));
    CHECK(!frog_vga_font_read_row(0u, 0u, NULL));
    CHECK(!frog_vga_font_write_glyph(FROG_VGA_FONT_GLYPHS, glyph));
    CHECK(!frog_vga_font_write_glyph(0u, NULL));
    CHECK(frog_vga_font_write_glyph(FROG_VGA_FONT_GLYPHS - 1u, glyph));
    for (row = 0u; row < FROG_VGA_GLYPH_HEIGHT; ++row) {
        CHECK(frog_vga_font_read_row(
            FROG_VGA_FONT_GLYPHS - 1u,
            row,
            &value
        ));
        CHECK(value == glyph[row]);
    }
    CHECK(guards_equal(font_memory.prefix, sizeof(font_memory.prefix), 0xa5u));
    CHECK(guards_equal(font_memory.suffix, sizeof(font_memory.suffix), 0xa5u));
    return true;
}

static bool test_keyboard_behavior(void)
{
    frog_keyboard_state_t first;
    frog_keyboard_state_t second;
    frog_keyboard_event_t event;

    frog_keyboard_init(&first);
    frog_keyboard_init(&second);
    CHECK(frog_keyboard_feed_set2(&first, 0x1cu, &event));
    CHECK(event.key == (frog_key_code_t)'a');
    CHECK(event.ascii == (uint8_t)'a');
    CHECK(event.pressed && !event.extended);
    CHECK(!frog_keyboard_feed_set2(&first, 0xf0u, &event));
    CHECK(first.break_pending);
    CHECK(frog_keyboard_feed_set2(&first, 0x1cu, &event));
    CHECK(!event.pressed && event.ascii == 0u);
    CHECK(!first.break_pending);

    CHECK(!frog_keyboard_feed_set2(&first, 0xe0u, &event));
    CHECK(!frog_keyboard_feed_set2(&first, 0xf0u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x75u, &event));
    CHECK(event.key == FROG_KEY_ARROW_UP);
    CHECK(!event.pressed && event.extended && event.ascii == 0u);
    CHECK(!first.break_pending && !first.extended_pending);
    CHECK(!frog_keyboard_feed_set2(&first, 0xe0u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x75u, &event));
    CHECK(event.key == FROG_KEY_ARROW_UP && event.pressed && event.extended);

    frog_keyboard_init(&first);
    CHECK(frog_keyboard_feed_set2(&first, 0x59u, &event));
    CHECK(first.right_shift && event.key == FROG_KEY_RIGHT_SHIFT);
    CHECK(frog_keyboard_feed_set2(&first, 0x16u, &event));
    CHECK(event.ascii == (uint8_t)'!');
    CHECK(!frog_keyboard_feed_set2(&first, 0xf0u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x59u, &event));
    CHECK(!first.right_shift && !event.pressed);

    CHECK(frog_keyboard_feed_set2(&first, 0x58u, &event));
    CHECK(first.caps_lock && event.key == FROG_KEY_CAPS_LOCK);
    CHECK(frog_keyboard_feed_set2(&first, 0x1cu, &event));
    CHECK(event.ascii == (uint8_t)'A');
    CHECK(frog_keyboard_feed_set2(&first, 0x12u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x1cu, &event));
    CHECK(event.ascii == (uint8_t)'a');
    CHECK(!frog_keyboard_feed_set2(&first, 0xf0u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x12u, &event));
    CHECK(!first.left_shift);
    CHECK(!frog_keyboard_feed_set2(&first, 0xf0u, &event));
    CHECK(frog_keyboard_feed_set2(&first, 0x58u, &event));
    CHECK(first.caps_lock);

    CHECK(frog_keyboard_feed_set2(&first, 0x00u, &event));
    CHECK(event.key == FROG_KEY_UNKNOWN && event.ascii == 0u);
    CHECK(frog_keyboard_feed_set2(&second, 0x1cu, &event));
    CHECK(event.ascii == (uint8_t)'a');
    CHECK(frog_keyboard_decode_set2(&first, 0xf0u, &event) ==
          FROG_KEYBOARD_DECODE_PENDING);
    CHECK(frog_keyboard_decode_set2(&first, 0xe0u, &event) ==
          FROG_KEYBOARD_DECODE_ERROR);
    CHECK(!first.break_pending && !first.extended_pending);
    return true;
}

typedef struct {
    const frog_scancode_result_t *results;
    const uint8_t *bytes;
    size_t count;
    size_t index;
    size_t recoveries;
} scripted_scancode_source_t;

static frog_scancode_result_t scripted_scancode_poll(
    void *context,
    uint8_t *scancode_byte
)
{
    scripted_scancode_source_t *source =
        (scripted_scancode_source_t *)context;
    frog_scancode_result_t result;

    if (source == NULL || scancode_byte == NULL) {
        return FROG_SCANCODE_ERROR;
    }
    if (source->index >= source->count) {
        return FROG_SCANCODE_EMPTY;
    }
    result = source->results[source->index];
    if (result == FROG_SCANCODE_BYTE) {
        *scancode_byte = source->bytes[source->index];
    }
    ++source->index;
    return result;
}

static void scripted_scancode_recover(void *context)
{
    scripted_scancode_source_t *source =
        (scripted_scancode_source_t *)context;

    if (source != NULL) {
        ++source->recoveries;
        source->index = source->count;
    }
}

static frog_scancode_source_config_t scripted_scancode_config(
    scripted_scancode_source_t *source
)
{
    frog_scancode_source_config_t config = {
        scripted_scancode_poll,
        scripted_scancode_recover,
        source
    };
    return config;
}

static bool test_default_stdio_source(
    scripted_scancode_source_t *ps2,
    scripted_scancode_source_t *uart
)
{
    frog_scan_string_t name;
    char name_bytes[4] = {0};

    memset(text_memory.bytes, ' ', sizeof(text_memory.bytes));
    frog_stdio_init_sources(
        scripted_scancode_config(ps2), scripted_scancode_config(uart)
    );
    name.data = name_bytes;
    name.capacity = sizeof(name_bytes);

    CHECK(frog_printf("Name? ") == 6);
    CHECK(frog_scanf("%3s", &name) == 1);
    CHECK(strcmp(name_bytes, "ada") == 0);
    CHECK(frog_printf("Hello %s!", name_bytes) == 10);
    CHECK(memcmp(&text_memory.bytes[0], "Name? ada", 9u) == 0);
    CHECK(memcmp(
        &text_memory.bytes[FROG_VGA_TEXT_COLS], "Hello ada!", 10u
    ) == 0);
    return true;
}

static bool test_default_stdio_facade(void)
{
    static const frog_scancode_result_t results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE,
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE
    };
    static const uint8_t bytes[] = {0x1cu, 0x23u, 0x1cu, 0x5au};
    scripted_scancode_source_t ps2 = {
        results, bytes, 4u, 0u, 0u
    };
    scripted_scancode_source_t empty_uart = {
        NULL, NULL, 0u, 0u, 0u
    };
    scripted_scancode_source_t empty_ps2 = {
        NULL, NULL, 0u, 0u, 0u
    };
    scripted_scancode_source_t uart = {
        results, bytes, 4u, 0u, 0u
    };
    static const frog_scancode_result_t error_results[] = {
        FROG_SCANCODE_ERROR
    };
    static const uint8_t error_bytes[] = {0u};
    scripted_scancode_source_t error = {
        error_results, error_bytes, 1u, 0u, 0u
    };
    char character = 0;

    CHECK(test_default_stdio_source(&ps2, &empty_uart));
    CHECK(test_default_stdio_source(&empty_ps2, &uart));
    frog_stdio_init_sources(
        scripted_scancode_config(&error),
        scripted_scancode_config(&empty_uart)
    );
    CHECK(frog_scanf("%c", &character) == FROG_IO_ERROR_INPUT);
    CHECK(error.recoveries == 1u && character == 0);

    memset(mmio_words, 0, sizeof(mmio_words));
    frog_stdio_init();
    CHECK((mmio_words[FROG_MMIO_PS2_CONTROL_OFFSET / sizeof(uint32_t)] &
           FROG_MMIO_PS2_CONTROL_ENABLE_MASK) != 0u);
    return true;
}

static bool test_keyboard_input_arbitration(void)
{
    static const frog_scancode_result_t ps2_owner_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_EMPTY, FROG_SCANCODE_BYTE
    };
    static const uint8_t ps2_owner_bytes[] = {0xe0u, 0u, 0x6bu};
    static const frog_scancode_result_t uart_wait_results[] = {
        FROG_SCANCODE_BYTE
    };
    static const uint8_t uart_wait_bytes[] = {0x1cu};
    static const frog_scancode_result_t uart_owner_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE,
        FROG_SCANCODE_EMPTY, FROG_SCANCODE_BYTE
    };
    static const uint8_t uart_owner_bytes[] = {0xe0u, 0xf0u, 0u, 0x6bu};
    static const frog_scancode_result_t alternating_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE
    };
    static const uint8_t ps2_alternating_bytes[] = {0x1cu, 0x32u};
    static const uint8_t uart_alternating_bytes[] = {0x21u, 0x23u};
    static const frog_scancode_result_t shift_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE,
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE,
        FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE, FROG_SCANCODE_BYTE
    };
    static const uint8_t shift_bytes[] = {
        0x12u, 0x1cu, 0xf0u, 0x1cu, 0xf0u, 0x12u,
        0x1cu, 0x1cu, 0x1cu
    };
    static const frog_scancode_result_t recovery_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_ERROR
    };
    static const uint8_t recovery_bytes[] = {0xe0u, 0u};
    static const frog_scancode_result_t reset_results[] = {
        FROG_SCANCODE_BYTE, FROG_SCANCODE_EMPTY, FROG_SCANCODE_BYTE
    };
    static const uint8_t reset_bytes[] = {0xf0u, 0u, 0x1cu};
    scripted_scancode_source_t ps2;
    scripted_scancode_source_t uart;
    frog_keyboard_input_t input;
    frog_keyboard_event_t event;
    char character;

    ps2 = (scripted_scancode_source_t){
        ps2_owner_results, ps2_owner_bytes, 3u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){
        uart_wait_results, uart_wait_bytes, 1u, 0u, 0u
    };
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EMPTY);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_PS2 && uart.index == 0u);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT);
    CHECK(event.key == FROG_KEY_ARROW_LEFT && event.pressed && event.extended);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT);
    CHECK(event.key == (frog_key_code_t)'a' && uart.index == 1u);

    ps2 = (scripted_scancode_source_t){
        uart_wait_results, uart_wait_bytes, 1u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){
        uart_owner_results, uart_owner_bytes, 4u, 0u, 0u
    };
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    input.next_source = FROG_KEYBOARD_SOURCE_UART;
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EMPTY);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_UART && ps2.index == 0u);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT);
    CHECK(event.key == FROG_KEY_ARROW_LEFT && !event.pressed && event.extended);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT);
    CHECK(event.key == (frog_key_code_t)'a' && ps2.index == 1u);

    ps2 = (scripted_scancode_source_t){
        alternating_results, ps2_alternating_bytes, 2u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){
        alternating_results, uart_alternating_bytes, 2u, 0u, 0u
    };
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == (frog_key_code_t)'a');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == (frog_key_code_t)'c');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == (frog_key_code_t)'b');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == (frog_key_code_t)'d');

    ps2 = (scripted_scancode_source_t){
        shift_results, shift_bytes, 9u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){NULL, NULL, 0u, 0u, 0u};
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == FROG_KEY_LEFT_SHIFT &&
          event.pressed);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.ascii == (uint8_t)'A');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == (frog_key_code_t)'a' &&
          !event.pressed);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.key == FROG_KEY_LEFT_SHIFT &&
          !event.pressed);
    CHECK(!input.keyboard.left_shift);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.ascii == (uint8_t)'a');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.ascii == (uint8_t)'a');
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EVENT && event.ascii == (uint8_t)'a');

    ps2 = (scripted_scancode_source_t){
        recovery_results, recovery_bytes, 2u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){NULL, NULL, 0u, 0u, 0u};
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    input.keyboard.left_shift = true;
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_ERROR);
    CHECK(ps2.recoveries == 1u);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_NONE);
    CHECK(!input.keyboard.left_shift && !input.keyboard.extended_pending);

    ps2 = (scripted_scancode_source_t){
        ps2_owner_results, ps2_owner_bytes, 2u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){NULL, NULL, 0u, 0u, 0u};
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EMPTY);
    frog_keyboard_input_clear(&input);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_NONE);
    CHECK(!input.keyboard.extended_pending && !input.keyboard.break_pending);
    CHECK(ps2.recoveries == 1u && uart.recoveries == 1u);

    ps2 = (scripted_scancode_source_t){
        reset_results, reset_bytes, 3u, 0u, 0u
    };
    uart = (scripted_scancode_source_t){NULL, NULL, 0u, 0u, 0u};
    frog_keyboard_input_init_sources(
        &input, scripted_scancode_config(&ps2), scripted_scancode_config(&uart)
    );
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EMPTY);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_PS2 &&
          input.keyboard.break_pending);
    frog_keyboard_input_reset(&input);
    CHECK(ps2.recoveries == 1u && ps2.index == ps2.count);
    CHECK(input.owner == FROG_KEYBOARD_SOURCE_NONE &&
          !input.keyboard.break_pending);
    CHECK(frog_keyboard_input_poll(&input, &event) ==
          FROG_KEYBOARD_POLL_EMPTY);

    event.key = (frog_key_code_t)'a';
    event.ascii = (uint8_t)'a';
    event.pressed = true;
    CHECK(frog_console_input_feed_event(&event, &character));
    CHECK(character == 'a');
    event.pressed = false;
    CHECK(!frog_console_input_feed_event(&event, &character));
    event.pressed = true;
    event.ascii = 0u;
    CHECK(!frog_console_input_feed_event(&event, &character));
    return true;
}

static bool test_platform_scancode_sources(void)
{
    uint8_t scancode = 0u;

    memset(mmio_words, 0, sizeof(mmio_words));
    CHECK(frog_uart_scancode_poll(NULL, &scancode) == FROG_SCANCODE_EMPTY);
    mmio_words[FROG_MMIO_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_UART_STATUS_INPUT_READY_MASK |
        FROG_MMIO_UART_STATUS_INPUT_OVERFLOW_MASK;
    mmio_words[FROG_MMIO_RX_DATA_OFFSET / sizeof(uint32_t)] = 0xe0u;
    CHECK(frog_uart_scancode_poll(NULL, &scancode) == FROG_SCANCODE_BYTE);
    CHECK(scancode == 0xe0u);
    mmio_words[FROG_MMIO_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_UART_STATUS_INPUT_OVERFLOW_MASK;
    CHECK(frog_uart_scancode_poll(NULL, &scancode) == FROG_SCANCODE_ERROR);

    mmio_words[FROG_MMIO_PS2_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_PS2_STATUS_ERROR_MASK;
    CHECK(frog_ps2_scancode_poll(NULL, &scancode) == FROG_SCANCODE_ERROR);
    mmio_words[FROG_MMIO_PS2_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_PS2_STATUS_VALID_MASK;
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] = 0x1cu;
    CHECK(frog_ps2_scancode_poll(NULL, &scancode) == FROG_SCANCODE_BYTE);
    CHECK(scancode == 0x1cu);
    CHECK(frog_uart_try_getc(NULL) == false);
    return true;
}

static bool test_console_behavior(void)
{
    static const uint8_t scancodes[] = {
        0x1cu,
        0xf0u, 0x1cu,
        0x12u, 0x16u,
        0xf0u, 0x16u,
        0xf0u, 0x12u,
        0x32u
    };
    scancode_source_t source = {
        scancodes,
        sizeof(scancodes) / sizeof(scancodes[0]),
        0u
    };
    frog_console_input_t console;
    char output[2] = {0};

    frog_console_input_init(&console);
    CHECK(frog_console_input_poll(
        &console, read_scancode, &source, output, 0u
    ) == 0u);
    CHECK(source.index == 0u);
    CHECK(frog_console_input_poll(
        &console, read_scancode, &source, output, sizeof(output)
    ) == 2u);
    CHECK(output[0] == 'a' && output[1] == '!');
    CHECK(source.index == 5u);
    CHECK(frog_console_input_poll(
        &console, read_scancode, &source, output, sizeof(output)
    ) == 1u);
    CHECK(output[0] == 'b');
    CHECK(source.index == source.count);
    CHECK(frog_console_input_poll(
        &console, read_scancode, &source, output, sizeof(output)
    ) == 0u);
    CHECK(frog_console_input_poll(
        NULL, read_scancode, &source, output, sizeof(output)
    ) == 0u);
    CHECK(frog_console_input_poll(
        &console, NULL, &source, output, sizeof(output)
    ) == 0u);
    CHECK(frog_console_input_poll(
        &console, read_scancode, &source, NULL, sizeof(output)
    ) == 0u);
    return true;
}

static bool test_ps2_adapter_behavior(void)
{
    frog_console_input_t console;
    frog_ps2_entry_t entry;
    uint8_t scancode = 0u;
    char output = 0;

    memset(mmio_words, 0, sizeof(mmio_words));
    mmio_words[FROG_MMIO_PS2_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_PS2_STATUS_VALID_MASK |
        (1u << FROG_MMIO_PS2_STATUS_COUNT_SHIFT);
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] = 0x1cu;

    CHECK(frog_ps2_fifo_count(frog_ps2_status_read_raw()) == 1u);
    CHECK(!frog_ps2_try_read(NULL));
    CHECK(frog_ps2_try_read(&entry));
    CHECK(entry.scan_code == 0x1cu);
    CHECK(!entry.parity_error && !entry.frame_error);

    /* This flat host MMIO fixture has no pop side effects, so each independent
     * transport case explicitly supplies a fresh entry. RTL DV owns pop/W1P. */
    mmio_words[FROG_MMIO_PS2_STATUS_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_PS2_STATUS_VALID_MASK |
        (1u << FROG_MMIO_PS2_STATUS_COUNT_SHIFT);
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] = 0x1cu;
    frog_console_input_init(&console);
    CHECK(frog_console_input_poll_ps2(&console, &output, 1u) == 1u);
    CHECK(output == 'a');

    CHECK(!frog_console_input_feed_scancode(&console, 0xf0u, &output));
    CHECK(console.keyboard.break_pending);
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] =
        0x32u | FROG_MMIO_PS2_DATA_PARITY_MASK;
    CHECK(frog_console_input_poll_ps2(&console, &output, 1u) == 0u);
    CHECK(!console.keyboard.break_pending);
    CHECK(!console.keyboard.extended_pending);

    CHECK(!frog_console_input_feed_scancode(&console, 0x12u, &output));
    CHECK(console.keyboard.left_shift);
    CHECK(!frog_console_input_feed_scancode(&console, 0xf0u, &output));
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] =
        0x12u | FROG_MMIO_PS2_DATA_FRAME_MASK;
    CHECK(frog_console_input_poll_ps2(&console, &output, 1u) == 0u);
    CHECK(!console.keyboard.left_shift && !console.keyboard.break_pending);
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] = 0x1cu;
    CHECK(frog_console_input_poll_ps2(&console, &output, 1u) == 1u);
    CHECK(output == 'a');

    CHECK(!frog_console_input_feed_scancode(&console, 0xf0u, &output));
    CHECK(console.keyboard.break_pending);
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] =
        0x32u | FROG_MMIO_PS2_DATA_PARITY_MASK;
    CHECK(!frog_ps2_scancode_source(&console, &scancode));
    CHECK(!console.keyboard.break_pending);
    CHECK(!console.keyboard.extended_pending);
    CHECK(!frog_ps2_scancode_source(NULL, &scancode));
    mmio_words[FROG_MMIO_PS2_DATA_OFFSET / sizeof(uint32_t)] = 0x1cu;
    CHECK(frog_console_input_poll(
        &console, frog_ps2_scancode_source, &console, &output, 1u
    ) == 1u);
    CHECK(output == 'a');

    frog_ps2_set_enabled(true);
    CHECK(mmio_words[FROG_MMIO_PS2_CONTROL_OFFSET / sizeof(uint32_t)] ==
          FROG_MMIO_PS2_CONTROL_ENABLE_MASK);
    frog_ps2_clear_fifo();
    CHECK(mmio_words[FROG_MMIO_PS2_CONTROL_OFFSET / sizeof(uint32_t)] ==
          (FROG_MMIO_PS2_CONTROL_ENABLE_MASK |
           FROG_MMIO_PS2_CONTROL_CLEAR_FIFO_MASK));
    mmio_words[FROG_MMIO_PS2_CONTROL_OFFSET / sizeof(uint32_t)] =
        FROG_MMIO_PS2_CONTROL_ENABLE_MASK;
    frog_ps2_clear_errors();
    CHECK(mmio_words[FROG_MMIO_PS2_CONTROL_OFFSET / sizeof(uint32_t)] ==
          (FROG_MMIO_PS2_CONTROL_ENABLE_MASK |
           FROG_MMIO_PS2_CONTROL_CLEAR_ERRORS_MASK));
    return true;
}

static bool test_joystick_api(void)
{
    for (uint32_t value = 0; value <= 4095u; value++) {
        mmio_words[FROG_MMIO_JOYSTICK_X_OFFSET / 4u] = value | 0xfffff000u;
        mmio_words[FROG_MMIO_JOYSTICK_Y_OFFSET / 4u] = (4095u - value) | 0xfffff000u;
        CHECK(frog_joystick_x_read() == value);
        CHECK(frog_joystick_y_read() == 4095u - value);
        CHECK(mmio_words[FROG_MMIO_JOYSTICK_X_OFFSET / 4u] == (value | 0xfffff000u));
    }
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 0xfffffffeu;
    CHECK(frog_joystick_button_pressed() == 0u);
    CHECK(mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] == 0xfffffffeu);
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 0xffffffffu;
    CHECK(frog_joystick_button_pressed() == 1u);
    CHECK(frog_joystick_button_pressed() == 1u);
    CHECK(mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] == 0xffffffffu);
    return true;
}

int main(void)
{
    if (!test_joystick_api()) return 1;
    if (!test_vga_text_boundaries() ||
        !test_vga_font_boundaries() ||
        !test_keyboard_behavior() ||
        !test_keyboard_input_arbitration() ||
        !test_default_stdio_facade() ||
        !test_platform_scancode_sources() ||
        !test_console_behavior() ||
        !test_ps2_adapter_behavior()) {
        return 1;
    }
    if (frog_console_cursor_smoke() != 0u) {
        fprintf(stderr, "console cursor smoke failed\n");
        return 1;
    }
    if (frog_format_smoke() != 0u) {
        char debug_buffer[128] = {0};
        frog_smoke_output_t debug_sink = {
            debug_buffer, sizeof(debug_buffer), 0u
        };
        frog_output_t debug_output;
        int debug_count;

        frog_output_init(
            &debug_output, frog_smoke_output_putc, &debug_sink
        );
        debug_count = frog_output_printf(
            &debug_output,
            "%c %s %d %u %x %x %X %%",
            'Z', "frog", (int32_t)(-2147483647 - 1), UINT32_MAX,
            0u, 0x89abcdefu, 0x89abcdefu
        );
        fprintf(stderr, "console format smoke failed: count=%d text=%s\n",
                debug_count, debug_buffer);
        return 1;
    }
    if (frog_parse_smoke() != 0u) {
        fprintf(stderr, "console parse smoke failed\n");
        return 1;
    }
    if (frog_line_and_scan_smoke() != 0u) {
        fprintf(stderr, "console line/scan smoke failed\n");
        return 1;
    }
    if (frog_stdio_smoke() != 0u) {
        fprintf(stderr, "default stdio smoke failed\n");
        return 1;
    }
    return 0;
}
