#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include <frog/memory_map.h>

#define DISPLAY_GUARD_BYTES 16u
#define DISPLAY_GUARD_VALUE 0xa5u
#define TEXT_SENTINEL_VALUE 0x5au
#define FONT_SENTINEL_VALUE 0xc3u

_Static_assert(FROG_VGA_TEXT_SIZE == FROG_VGA_FONT_SIZE,
               "host display guard type requires equal mapped sizes");

typedef struct {
    uint8_t prefix[DISPLAY_GUARD_BYTES];
    uint8_t bytes[FROG_VGA_TEXT_SIZE];
    uint8_t suffix[DISPLAY_GUARD_BYTES];
} guarded_display_memory_t;

static uint32_t mmio_words[FROG_UART_CTRL_SIZE / sizeof(uint32_t)];
static guarded_display_memory_t text_memory;
static guarded_display_memory_t font_memory;

#define text_bytes (text_memory.bytes)
#define font_bytes (font_memory.bytes)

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
#include "../../src/sw/runtime/uart.c"
#include "../../src/sw/runtime/keyboard_input.c"

#include "../../src/sw/runtime/joystick.c"
#include "../../src/sw/runtime/directional_input.c"
#include "../../src/sw/runtime/console_io.c"
#include "../../src/sw/runtime/stdio.c"

#define frog_demo_signature frog_tic_test_signature
#define main frog_tic_test_main
static uint32_t frog_tic_test_cycles;
#define FROG_TIC_READ_CYCLES() frog_tic_test_cycles
#include "../../src/sw/runtime/tic_tac_toe.c"
#undef FROG_TIC_READ_CYCLES
#undef main
#undef frog_demo_signature

#define frog_demo_signature frog_snake_test_signature
#define main frog_snake_test_main
#include "../../src/sw/runtime/snake_game.c"
#undef main
#undef frog_demo_signature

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

#define frog_demo_signature frog_fpga_demo_signature
#define main frog_fpga_demo_main
#define FROG_FPGA_DEMO_LED_PARTY_DELAY 1u
#include "../../src/sw/runtime/fpga_demo.c"
#undef FROG_FPGA_DEMO_LED_PARTY_DELAY
#undef main
#undef frog_demo_signature

#define frog_demo_signature frog_welcome_signature
#define main frog_welcome_main
#include "../../src/sw/runtime/frog_welcome.c"
#undef main
#undef frog_demo_signature

#define frog_demo_signature frog_tetris_signature
#define main frog_tetris_main
#define FROG_TETRIS_LOOP_DELAY 1u
#include "../../src/sw/runtime/tetris_game.c"
#undef FROG_TETRIS_LOOP_DELAY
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

static void reset_display_memory(
    guarded_display_memory_t *memory,
    uint8_t fill
)
{
    memset(memory, DISPLAY_GUARD_VALUE, sizeof(*memory));
    memset(memory->bytes, fill, sizeof(memory->bytes));
}

static bool display_guards_intact(const guarded_display_memory_t *memory)
{
    size_t index;

    for (index = 0u; index < DISPLAY_GUARD_BYTES; ++index) {
        if (memory->prefix[index] != DISPLAY_GUARD_VALUE ||
            memory->suffix[index] != DISPLAY_GUARD_VALUE) {
            return false;
        }
    }
    return true;
}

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
    static const uint8_t expected_glyph[FROG_VGA_GLYPH_HEIGHT] = {
        0xffu, 0x81u, 0xbdu, 0xa5u,
        0xa5u, 0xbdu, 0x81u, 0xffu,
        0xffu, 0x81u, 0xbdu, 0xa5u,
        0xa5u, 0xbdu, 0x81u, 0xffu
    };
    static const char banner[] = "FROG VGA PIXEL SMOKE";
    size_t glyph_base = FROG_VGA_DEMO_CODEPOINT * FROG_VGA_GLYPH_HEIGHT;
    size_t index;

    memset(mmio_words, 0, sizeof(mmio_words));
    reset_display_memory(&text_memory, TEXT_SENTINEL_VALUE);
    reset_display_memory(&font_memory, FONT_SENTINEL_VALUE);
    frog_vga_pixel_signature = 0u;

    CHECK(frog_vga_pixel_smoke_main() == 0);
    CHECK(frog_vga_pixel_signature == FROG_VGA_PIXEL_PASS);
    for (index = 0u; index < FROG_VGA_TEXT_VISIBLE_BYTES; ++index) {
        uint8_t expected = (uint8_t)' ';

        if (index < sizeof(banner) - 1u) {
            expected = (uint8_t)banner[index];
        } else if (index == 2u * FROG_VGA_TEXT_COLS) {
            expected = FROG_VGA_DEMO_CODEPOINT;
        }
        CHECK(text_bytes[index] == expected);
    }
    for (index = FROG_VGA_TEXT_VISIBLE_BYTES;
         index < FROG_VGA_TEXT_SIZE;
         ++index) {
        CHECK(text_bytes[index] == TEXT_SENTINEL_VALUE);
    }
    for (index = 0u; index < FROG_VGA_FONT_SIZE; ++index) {
        uint8_t expected = FONT_SENTINEL_VALUE;

        if (index >= glyph_base &&
            index < glyph_base + FROG_VGA_GLYPH_HEIGHT) {
            expected = expected_glyph[index - glyph_base];
        }
        CHECK(font_bytes[index] == expected);
    }
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xf1u);
    CHECK(display_guards_intact(&text_memory));
    CHECK(display_guards_intact(&font_memory));
    return true;
}

static bool test_console_demo(void)
{
    static const char banner[] = "FROG CONSOLE";
    size_t index;

    memset(mmio_words, 0, sizeof(mmio_words));
    reset_display_memory(&text_memory, TEXT_SENTINEL_VALUE);
    frog_console_demo_signature = 0u;

    CHECK(frog_console_demo_main() == 0);
    CHECK(frog_console_demo_signature == FROG_CONSOLE_DEMO_PASS);
    for (index = 0u; index < FROG_VGA_TEXT_VISIBLE_BYTES; ++index) {
        uint8_t expected = index < sizeof(banner) - 1u ?
                           (uint8_t)banner[index] : (uint8_t)' ';

        CHECK(text_bytes[index] == expected);
    }
    for (index = FROG_VGA_TEXT_VISIBLE_BYTES;
         index < FROG_VGA_TEXT_SIZE;
         ++index) {
        CHECK(text_bytes[index] == TEXT_SENTINEL_VALUE);
    }
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xe0u);
    CHECK(display_guards_intact(&text_memory));
    return true;
}

static bool test_fpga_demo_application_input_logic(void)
{
    uint8_t expected_text[FROG_VGA_TEXT_VISIBLE_BYTES];
    uint32_t run_counter_before_party;

    memset(mmio_words, 0, sizeof(mmio_words));
    reset_display_memory(&text_memory, TEXT_SENTINEL_VALUE);
    frog_fpga_demo_signature = 0u;

    frog_fpga_demo_initialize();

    CHECK(frog_fpga_demo_signature == FROG_FPGA_DEMO_READY);
    CHECK(MMIO_WORD(FROG_MMIO_LEDR_OFFSET) == FROG_FPGA_DEMO_WAITING);
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xa0u);
    CHECK(frog_demo_input_count == 0u);
    CHECK(frog_demo_last_input == 0u);
    CHECK(frog_demo_solved == 0u);
    CHECK(frog_demo_streak == 0u);

    memset(expected_text, (uint8_t)' ', sizeof(expected_text));
    for (size_t column = 20u; column <= 59u; ++column) {
        expected_text[4u * FROG_VGA_TEXT_COLS + column] = (uint8_t)'-';
        expected_text[20u * FROG_VGA_TEXT_COLS + column] = (uint8_t)'-';
    }
    memcpy(
        &expected_text[4u * FROG_VGA_TEXT_COLS + 31u],
        " FROG MATH POND ",
        sizeof(" FROG MATH POND ") - 1u
    );
    expected_text[4u * FROG_VGA_TEXT_COLS + 20u] = (uint8_t)'+';
    expected_text[4u * FROG_VGA_TEXT_COLS + 59u] = (uint8_t)'+';
    expected_text[20u * FROG_VGA_TEXT_COLS + 20u] = (uint8_t)'+';
    expected_text[20u * FROG_VGA_TEXT_COLS + 59u] = (uint8_t)'+';
    for (size_t row = 5u; row < 20u; ++row) {
        expected_text[row * FROG_VGA_TEXT_COLS + 20u] = (uint8_t)'|';
        expected_text[row * FROG_VGA_TEXT_COLS + 59u] = (uint8_t)'|';
    }
    memcpy(
        &expected_text[FROG_FPGA_DEMO_STATS_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_STATS_COLUMN],
        "SOLVED 00  STREAK 00",
        sizeof("SOLVED 00  STREAK 00") - 1u
    );
    memcpy(
        &expected_text[FROG_FPGA_DEMO_WELCOME_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_WELCOME_COLUMN],
        FROG_FPGA_DEMO_WELCOME,
        sizeof(FROG_FPGA_DEMO_WELCOME) - 1u
    );
    memcpy(
        &expected_text[FROG_FPGA_DEMO_QUESTION_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_QUESTION_COLUMN],
        FROG_FPGA_DEMO_INITIAL,
        sizeof(FROG_FPGA_DEMO_INITIAL) - 1u
    );
    memcpy(
        &expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_INPUT_LABEL_COLUMN],
        FROG_FPGA_DEMO_INPUT_LABEL,
        sizeof(FROG_FPGA_DEMO_INPUT_LABEL) - 1u
    );
    expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                  FROG_FPGA_DEMO_INPUT_COLUMN] = (uint8_t)'_';
    memcpy(
        &expected_text[FROG_FPGA_DEMO_INSTRUCTION_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_INSTRUCTION_COLUMN],
        FROG_FPGA_DEMO_INSTRUCTION,
        sizeof(FROG_FPGA_DEMO_INSTRUCTION) - 1u
    );
    memcpy(
        &expected_text[FROG_FPGA_DEMO_MODE_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_MODE_COLUMN],
        FROG_FPGA_DEMO_INPUT_READY,
        sizeof(FROG_FPGA_DEMO_INPUT_READY) - 1u
    );
    CHECK(memcmp(text_bytes, expected_text, sizeof(expected_text)) == 0);

    frog_fpga_demo_show_question(frog_fpga_demo_questions[0].prompt);
    memset(
        &expected_text[FROG_FPGA_DEMO_QUESTION_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_QUESTION_COLUMN],
        (uint8_t)' ',
        FROG_FPGA_DEMO_QUESTION_WIDTH
    );
    memcpy(
        &expected_text[FROG_FPGA_DEMO_QUESTION_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_QUESTION_COLUMN],
        frog_fpga_demo_questions[0].prompt,
        strlen(frog_fpga_demo_questions[0].prompt)
    );
    memset(
        &expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_INPUT_COLUMN],
        (uint8_t)' ',
        FROG_FPGA_DEMO_INPUT_WIDTH
    );
    expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                  FROG_FPGA_DEMO_INPUT_COLUMN] = (uint8_t)'_';
    CHECK(memcmp(text_bytes, expected_text, sizeof(expected_text)) == 0);

    frog_fpga_demo_show_input("60");
    expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                  FROG_FPGA_DEMO_INPUT_COLUMN] = (uint8_t)'6';
    expected_text[FROG_FPGA_DEMO_INPUT_ROW * FROG_VGA_TEXT_COLS +
                  FROG_FPGA_DEMO_INPUT_COLUMN + 1u] = (uint8_t)'0';
    frog_fpga_demo_show_feedback(FROG_FPGA_DEMO_WRONG);
    memcpy(
        &expected_text[FROG_FPGA_DEMO_FEEDBACK_ROW * FROG_VGA_TEXT_COLS +
                       FROG_FPGA_DEMO_FEEDBACK_COLUMN],
        FROG_FPGA_DEMO_WRONG,
        sizeof(FROG_FPGA_DEMO_WRONG) - 1u
    );
    CHECK(memcmp(text_bytes, expected_text, sizeof(expected_text)) == 0);

    CHECK(!frog_fpga_demo_text_equal("5", frog_fpga_demo_questions[0].answer));
    CHECK(frog_fpga_demo_text_equal("4", frog_fpga_demo_questions[0].answer));
    CHECK(frog_fpga_demo_text_equal("56", frog_fpga_demo_questions[1].answer));
    CHECK(!frog_fpga_demo_text_equal("5", frog_fpga_demo_questions[1].answer));
    CHECK(frog_fpga_demo_lower('Y') == 'y');
    CHECK(frog_fpga_demo_lower('q') == 'q');

    run_counter_before_party = frog_demo_run_counter;
    frog_fpga_demo_led_party();
    CHECK(frog_demo_run_counter == run_counter_before_party + 20u);
    CHECK(MMIO_WORD(FROG_MMIO_LEDR_OFFSET) == FROG_FPGA_DEMO_WAITING);
    CHECK(display_guards_intact(&text_memory));
    return true;
}

static bool test_frog_welcome_board_demo(void)
{
    static const char *const expected_modes[8] = {
        "0x0  WORD NAME",
        "0x1  WORD HEX",
        "0x2  WORD LOW16",
        "0x3  INDEX",
        "0x4  SWITCHES",
        "0x5  LED WALK",
        "0x6  INVERT WORD",
        "0x7  WORD XOR SW",
    };
    static const uint32_t expected_hex_values[8] = {
        0u, 0x4d4943u, 0x004943u, 2u,
        0x0002a4u, 4u, 0xb2b6bcu, 0x4d4be4u,
    };
    static const uint32_t expected_ledr_values[8] = {
        0u, 0x143u, 0x143u, 4u,
        0x2a4u, 4u, 0x2bcu, 0x3e4u,
    };
    static const char *const expected_remaining_labels[4] = {
        "F00D", "BEEF", "CAFE", "SHArOn",
    };
    frog_welcome_state_t state;
    size_t mode;

    memset(mmio_words, 0, sizeof(mmio_words));
    reset_display_memory(&text_memory, TEXT_SENTINEL_VALUE);
    frog_welcome_signature = 0u;

    frog_welcome_initialize(&state);

    CHECK(frog_welcome_signature == FROG_WELCOME_READY);
    CHECK(state.index == 0u);
    CHECK(state.mode == 0u);
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xf0u);
    CHECK(memcmp(&text_bytes[2u * FROG_VGA_TEXT_COLS + 20u],
                 "KEREN AND HILA PRESENT: F.R.O.G.", 32u) == 0);
    for (mode = 0u; mode < FROG_VGA_TEXT_COLS; ++mode) {
        CHECK(text_bytes[26u * FROG_VGA_TEXT_COLS + mode] == (uint8_t)' ');
    }
    CHECK(memcmp(&text_bytes[FROG_WELCOME_MODE_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "0x0  WORD NAME", 14u) == 0);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_WORD_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "0x53484152", 10u) == 0);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_HEX_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "SHArOn", 6u) == 0);
    CHECK(MMIO_WORD(FROG_MMIO_HEX0_OFFSET) == 0xabu);
    CHECK(MMIO_WORD(FROG_MMIO_HEX1_OFFSET) == 0xc0u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX2_OFFSET) == 0xafu);
    CHECK(MMIO_WORD(FROG_MMIO_HEX3_OFFSET) == 0x88u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX4_OFFSET) == 0x89u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX5_OFFSET) == 0x92u);
    CHECK(MMIO_WORD(FROG_MMIO_LEDR_OFFSET) == 0x152u);

    MMIO_WORD(FROG_MMIO_KEY_OFFSET) = FROG_WELCOME_KEY1_MASK;
    frog_welcome_poll(&state);
    CHECK(state.index == 1u);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_WORD_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "0x48494C41", 10u) == 0);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_HEX_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "HILA", 4u) == 0);
    CHECK(MMIO_WORD(FROG_MMIO_HEX0_OFFSET) == 0x88u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX1_OFFSET) == 0xc7u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX2_OFFSET) == 0xf9u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX3_OFFSET) == 0x89u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX4_OFFSET) == 0xffu);
    CHECK(MMIO_WORD(FROG_MMIO_HEX5_OFFSET) == 0xffu);

    frog_welcome_poll(&state);
    CHECK(state.index == 1u);
    MMIO_WORD(FROG_MMIO_KEY_OFFSET) = 0u;
    frog_welcome_poll(&state);
    MMIO_WORD(FROG_MMIO_KEY_OFFSET) = FROG_WELCOME_KEY1_MASK;
    frog_welcome_poll(&state);
    CHECK(state.index == 2u);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_WORD_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "0x414D4943", 10u) == 0);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_HEX_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "AMICHA", 6u) == 0);
    CHECK(MMIO_WORD(FROG_MMIO_HEX0_OFFSET) == 0x88u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX1_OFFSET) == 0x89u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX2_OFFSET) == 0xc6u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX3_OFFSET) == 0xf9u);
    CHECK(MMIO_WORD(FROG_MMIO_HEX4_OFFSET) == 0xabu);
    CHECK(MMIO_WORD(FROG_MMIO_HEX5_OFFSET) == 0x88u);

    MMIO_WORD(FROG_MMIO_KEY_OFFSET) = 0u;
    for (mode = 1u; mode < 8u; ++mode) {
        char expected_hex[9];

        MMIO_WORD(FROG_MMIO_SW_OFFSET) = 0x2a0u | (uint32_t)mode;
        frog_welcome_poll(&state);
        (void)snprintf(
            expected_hex,
            sizeof(expected_hex),
            "0x%06X",
            (unsigned int)expected_hex_values[mode]
        );
        CHECK(state.mode == mode);
        CHECK(MMIO_WORD(FROG_MMIO_LEDR_OFFSET) == expected_ledr_values[mode]);
        CHECK(memcmp(&text_bytes[FROG_WELCOME_MODE_ROW * FROG_VGA_TEXT_COLS +
                                 FROG_WELCOME_VALUE_COLUMN],
                     expected_modes[mode], strlen(expected_modes[mode])) == 0);
        CHECK(memcmp(&text_bytes[FROG_WELCOME_HEX_ROW * FROG_VGA_TEXT_COLS +
                                 FROG_WELCOME_VALUE_COLUMN],
                     expected_hex, 8u) == 0);
        if (mode == 5u) {
            CHECK(MMIO_WORD(FROG_MMIO_HEX0_OFFSET) == 0x99u);
            CHECK(MMIO_WORD(FROG_MMIO_HEX1_OFFSET) == 0xc0u);
            CHECK(MMIO_WORD(FROG_MMIO_HEX5_OFFSET) == 0xc0u);
        }
    }

    MMIO_WORD(FROG_MMIO_SW_OFFSET) = 0u;
    frog_welcome_poll(&state);
    for (mode = 0u; mode < 4u; ++mode) {
        MMIO_WORD(FROG_MMIO_KEY_OFFSET) = FROG_WELCOME_KEY1_MASK;
        frog_welcome_poll(&state);
        CHECK(memcmp(
            &text_bytes[FROG_WELCOME_HEX_ROW * FROG_VGA_TEXT_COLS +
                        FROG_WELCOME_VALUE_COLUMN],
            expected_remaining_labels[mode],
            strlen(expected_remaining_labels[mode])
        ) == 0);
        MMIO_WORD(FROG_MMIO_KEY_OFFSET) = 0u;
        frog_welcome_poll(&state);
    }
    CHECK(state.index == 0u);
    CHECK(memcmp(&text_bytes[FROG_WELCOME_WORD_ROW * FROG_VGA_TEXT_COLS +
                             FROG_WELCOME_VALUE_COLUMN],
                 "0x53484152", 10u) == 0);
    CHECK(display_guards_intact(&text_memory));
    return true;
}

static unsigned tetris_mask_cell_count(uint16_t mask)
{
    unsigned count = 0u;

    for (unsigned bit = 0u; bit < 16u; ++bit) {
        if ((mask & ((uint16_t)1u << bit)) != 0u) {
            ++count;
        }
    }
    return count;
}

static unsigned tetris_visible_cell_count(uint8_t left_glyph, uint8_t right_glyph)
{
    unsigned count = 0u;
    int row;
    int column;

    for (row = 0; row < FROG_TETRIS_HEIGHT; ++row) {
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            size_t screen_column = FROG_TETRIS_LEFT + 1u +
                (size_t)column * FROG_TETRIS_CELL_WIDTH;
            size_t index =
                (FROG_TETRIS_TOP + (size_t)row) * FROG_VGA_TEXT_COLS +
                screen_column;

            if (text_bytes[index] == left_glyph &&
                text_bytes[index + 1u] == right_glyph) {
                ++count;
            }
        }
    }
    return count;
}

static bool test_tetris_deterministic_game_rules(void)
{
    bool seen[FROG_TETRIS_PIECE_COUNT] = {false};
    frog_tetris_piece_t piece;
    size_t index;
    uint32_t dropped;
    int row;
    int column;

    CHECK(FROG_TETRIS_WIDTH == 10);
    CHECK(FROG_TETRIS_HEIGHT == 18);
    CHECK(FROG_TETRIS_PIECE_COUNT == 7);
    for (index = 0u; index < FROG_TETRIS_PIECE_COUNT; ++index) {
        for (unsigned rotation = 0u; rotation < 4u; ++rotation) {
            CHECK(tetris_mask_cell_count(
                frog_tetris_masks[index][rotation]
            ) == 4u);
        }
    }

    for (index = 0u; index < sizeof(frog_tetris_sequence); ++index) {
        CHECK(frog_tetris_sequence[index] < FROG_TETRIS_PIECE_COUNT);
        seen[frog_tetris_sequence[index]] = true;
    }
    for (index = 0u; index < FROG_TETRIS_PIECE_COUNT; ++index) {
        CHECK(seen[index]);
    }
    for (index = 0u; index < 5u; ++index) {
        CHECK(frog_tetris_sequence_at(index) == FROG_TETRIS_O);
    }
    CHECK(frog_tetris_sequence_at(sizeof(frog_tetris_sequence)) ==
          frog_tetris_sequence_at(0u));

    frog_tetris_reset_board();
    piece = frog_tetris_spawn(FROG_TETRIS_T);
    CHECK(frog_tetris_fits(&piece));
    CHECK(frog_tetris_move(&piece, -1, 0));
    CHECK(frog_tetris_move(&piece, 1, 0));
    CHECK(frog_tetris_rotate(&piece));
    CHECK(piece.rotation == 1u);
    CHECK(frog_tetris_score == 0u);

    frog_tetris_reset_board();
    piece = frog_tetris_spawn(FROG_TETRIS_O);
    frog_tetris_draw_frame();
    CHECK(MMIO_WORD(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) == 0xb0u);
    frog_tetris_draw(
        &piece, FROG_TETRIS_I, FROG_TETRIS_STATE_RUNNING
    );
    CHECK(tetris_visible_cell_count(
        FROG_TETRIS_BLOCK_LEFT_GLYPH, FROG_TETRIS_BLOCK_RIGHT_GLYPH
    ) == 4u);
    CHECK(tetris_visible_cell_count(
        FROG_TETRIS_GHOST_LEFT_GLYPH, FROG_TETRIS_GHOST_RIGHT_GLYPH
    ) == 4u);
    CHECK(tetris_visible_cell_count(
        FROG_TETRIS_GRID_LEFT_GLYPH, FROG_TETRIS_GRID_RIGHT_GLYPH
    ) == 172u);
    for (index = 0u; index < 10u; ++index) {
        CHECK(frog_tetris_soft_drop(&piece));
    }
    CHECK(piece.y == 10);
    CHECK(frog_tetris_score == 0u);
    frog_tetris_hard_drop(&piece);
    dropped = (uint32_t)piece.y;
    CHECK(dropped == 16u);
    CHECK(!frog_tetris_move(&piece, 0, 1));
    CHECK(frog_tetris_score == 0u);
    frog_tetris_lock(&piece);
    CHECK(frog_tetris_pieces == 1u);
    CHECK(frog_tetris_score == 4u);
    CHECK(frog_tetris_board[16][4] == 1u);
    CHECK(frog_tetris_board[17][5] == 1u);
    frog_tetris_draw(NULL, FROG_TETRIS_I, FROG_TETRIS_STATE_RUNNING);
    CHECK(tetris_visible_cell_count(
        FROG_TETRIS_BLOCK_LEFT_GLYPH, FROG_TETRIS_BLOCK_RIGHT_GLYPH
    ) == 4u);
    CHECK(tetris_visible_cell_count(
        FROG_TETRIS_GRID_LEFT_GLYPH, FROG_TETRIS_GRID_RIGHT_GLYPH
    ) == 176u);
    frog_tetris_lock(&piece);
    CHECK(frog_tetris_pieces == 1u);
    CHECK(frog_tetris_score == 4u);

    frog_tetris_reset_board();
    for (row = FROG_TETRIS_HEIGHT - 2;
         row < FROG_TETRIS_HEIGHT;
         ++row) {
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            frog_tetris_board[row][column] =
                (column == 4 || column == 5) ? 0u : 1u;
        }
    }
    piece = frog_tetris_spawn(FROG_TETRIS_O);
    dropped = 0u;
    while (frog_tetris_move(&piece, 0, 1)) {
        ++dropped;
    }
    CHECK(dropped == 16u);
    frog_tetris_lock(&piece);
    CHECK(frog_tetris_score == 4u);
    CHECK(frog_tetris_clear_lines() == 2u);
    CHECK(frog_tetris_lines == 2u);
    CHECK(frog_tetris_score == 4u);
    CHECK(frog_tetris_level == 2u);
    CHECK(frog_tetris_drop_ms == 350u);
    for (row = 0; row < FROG_TETRIS_HEIGHT; ++row) {
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            CHECK(frog_tetris_board[row][column] == 0u);
        }
    }

    frog_tetris_lines = 12u;
    frog_tetris_update_level();
    CHECK(frog_tetris_level == FROG_TETRIS_MAX_LEVEL);
    CHECK(frog_tetris_drop_ms == FROG_TETRIS_MIN_DROP_MS);

    frog_tetris_reset_board();
    piece = frog_tetris_spawn(FROG_TETRIS_O);
    frog_tetris_board[1][4] = 1u;
    CHECK(!frog_tetris_fits(&piece));
    frog_tetris_draw_frame();
    frog_tetris_draw(
        NULL, FROG_TETRIS_I, FROG_TETRIS_STATE_GAME_OVER
    );
    CHECK(memcmp(
        &text_bytes[11u * FROG_VGA_TEXT_COLS + 38u], "GAME OVER", 9u
    ) == 0);
    for (column = 38; column <= 44; column += 2) {
        CHECK(text_bytes[6u * FROG_VGA_TEXT_COLS + (size_t)column] ==
              FROG_TETRIS_BLOCK_LEFT_GLYPH);
        CHECK(text_bytes[6u * FROG_VGA_TEXT_COLS + (size_t)column + 1u] ==
              FROG_TETRIS_BLOCK_RIGHT_GLYPH);
    }
    return true;
}

typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t next;
} snake_test_keys_t;

static frog_scancode_result_t snake_test_poll(void *context, uint8_t *value)
{
    snake_test_keys_t *keys = context;
    if (keys->next == keys->count) return FROG_SCANCODE_EMPTY;
    *value = keys->bytes[keys->next++];
    return FROG_SCANCODE_BYTE;
}

static bool test_snake_input_arbitration(void)
{
    /* Release W, press W, release W, press A: drain releases and use last key. */
    const uint8_t turns[] = {0xf0u, 0x1du, 0x1du, 0xf0u, 0x1du, 0x1cu};
    const uint8_t commands[] = {0x4du, 0xf0u, 0x4du, 0x2du, 0x15u};
    const uint8_t enter[] = {0x5au};
    const frog_input_direction_t requests[] = {FROG_INPUT_UP, FROG_INPUT_DOWN, FROG_INPUT_LEFT, FROG_INPUT_RIGHT};
    const frog_snake_direction_t opposite[] = {
        FROG_SNAKE_DOWN, FROG_SNAKE_UP,
        FROG_SNAKE_RIGHT_DIRECTION, FROG_SNAKE_LEFT_DIRECTION
    };
    for (unsigned source = 0u; source < 2u; ++source) {
        snake_test_keys_t keys = {turns, sizeof(turns), 0u};
        frog_scancode_source_config_t active = {snake_test_poll, NULL, &keys};
        frog_scancode_source_config_t empty = {NULL, NULL, NULL};
        frog_keyboard_input_init_sources(&frog_snake_input,
            source == 0u ? active : empty, source == 1u ? active : empty);
        MMIO_WORD(FROG_MMIO_JOYSTICK_X_OFFSET) = 1350u;
        MMIO_WORD(FROG_MMIO_JOYSTICK_Y_OFFSET) = 1360u;
        MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 0u;
        frog_snake_joystick.button_pressed = false;
        frog_snake_joystick.press_pending = false;
        frog_snake_controls_t controls = frog_snake_read_controls();
        CHECK(controls.direction == FROG_INPUT_LEFT && keys.next == sizeof(turns));
        /* Two queued turns cannot turn right -> up -> left in one movement. */
        CHECK(frog_snake_turn(FROG_SNAKE_RIGHT_DIRECTION, controls.direction) ==
              FROG_SNAKE_RIGHT_DIRECTION);
        CHECK(frog_snake_read_controls().direction == 0);
        keys.next = 0u;
        MMIO_WORD(FROG_MMIO_JOYSTICK_Y_OFFSET) = 0u;
        CHECK(frog_snake_read_controls().direction == FROG_INPUT_LEFT); // Keyboard wins tilt.
        CHECK(frog_snake_read_controls().direction == FROG_INPUT_UP); // Tilt resumes.
        for (size_t i = 0u; i < 4u; ++i) {
            CHECK(frog_snake_turn(opposite[i], requests[i]) == opposite[i]);
            CHECK(frog_snake_turn((frog_snake_direction_t)i, requests[i]) ==
                  (frog_snake_direction_t)i);
        }
        CHECK(frog_snake_turn(FROG_SNAKE_RIGHT_DIRECTION, FROG_INPUT_UP) == FROG_SNAKE_UP);
        CHECK(frog_snake_turn(FROG_SNAKE_UP, FROG_INPUT_LEFT) == FROG_SNAKE_LEFT_DIRECTION);
        keys = (snake_test_keys_t){commands, sizeof(commands), 0u};
        MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 1u;
        controls = frog_snake_read_controls();
        CHECK(controls.toggle_pause && controls.command == 'r');
        controls = frog_snake_read_controls();
        CHECK(!controls.toggle_pause && controls.command == 'q');
        keys = (snake_test_keys_t){enter, sizeof(enter), 0u};
        CHECK(frog_snake_wait_for_start()); // Enter works with held SW.
    }
    return true;
}

static bool test_snake_joystick(void)
{
    const uint32_t positions[][2] = {
        {1350u, 1360u}, {1400u, 1300u}, {0u, 1360u}, {2750u, 1360u},
        {1350u, 0u}, {1350u, 2785u}, {2700u, 2000u}, {1600u, 0u}
    };
    const frog_input_direction_t expected[] = {FROG_INPUT_CENTER, FROG_INPUT_CENTER, FROG_INPUT_LEFT, FROG_INPUT_RIGHT, FROG_INPUT_UP, FROG_INPUT_DOWN, FROG_INPUT_RIGHT, FROG_INPUT_UP};
    for (size_t i = 0; i < sizeof(expected) / sizeof(expected[0]); ++i) {
        mmio_words[FROG_MMIO_JOYSTICK_X_OFFSET / 4u] = positions[i][0];
        mmio_words[FROG_MMIO_JOYSTICK_Y_OFFSET / 4u] = positions[i][1];
        CHECK(frog_joystick_direction() == expected[i]);
    }
    frog_snake_joystick.button_pressed = false;
    frog_snake_joystick.press_pending = false;
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 0;
    CHECK(!frog_directional_input_take_press(&frog_snake_joystick));
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 1;
    CHECK(frog_directional_input_take_press(&frog_snake_joystick));
    CHECK(!frog_directional_input_take_press(&frog_snake_joystick));
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 0;
    frog_directional_input_sample(&frog_snake_joystick);
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 1;
    frog_directional_input_sample(&frog_snake_joystick);
    mmio_words[FROG_MMIO_JOYSTICK_STATUS_OFFSET / 4u] = 0;
    frog_directional_input_sample(&frog_snake_joystick);
    CHECK(frog_directional_input_take_press(&frog_snake_joystick)); // A tap during the movement delay is retained.
    CHECK(!frog_directional_input_take_press(&frog_snake_joystick));
    return true;
}

static void frog_tic_test_center(void)
{
    frog_tic_move_cursor(FROG_INPUT_CENTER);
    frog_tic_test_cycles += FROG_TIC_CENTER_CYCLES;
    frog_tic_move_cursor(FROG_INPUT_CENTER);
}

static bool test_tic_stick_single_step(void)
{
    /* One brief CENTER sample during a tilt must not turn 2 -> 5 into 2 -> 8. */
    frog_tic_selected = 1u;
    frog_tic_stick_ready = true;
    frog_tic_test_cycles = 0u;
    frog_tic_move_cursor(FROG_INPUT_DOWN);
    CHECK(frog_tic_selected == 4u);
    frog_tic_test_cycles += 25000u; // 1 ms at the board's 25 MHz CPU clock.
    frog_tic_move_cursor(FROG_INPUT_CENTER);
    frog_tic_test_cycles += 25000u;
    frog_tic_move_cursor(FROG_INPUT_DOWN);
    CHECK(frog_tic_selected == 4u);
    frog_tic_test_center();
    frog_tic_move_cursor(FROG_INPUT_DOWN);
    CHECK(frog_tic_selected == 7u); // A deliberate second excursion: 5 -> 8.

    const frog_input_direction_t directions[] = {
        FROG_INPUT_UP, FROG_INPUT_DOWN, FROG_INPUT_LEFT, FROG_INPUT_RIGHT
    };
    const size_t adjacent[4][9] = {
        {0,1,2,0,1,2,3,4,5}, {3,4,5,6,7,8,6,7,8},
        {0,0,1,3,3,4,6,6,7}, {1,2,2,4,5,5,7,8,8}
    };
    for (size_t d = 0u; d < 4u; ++d) {
        for (size_t start = 0u; start < 9u; ++start) {
            frog_tic_selected = start;
            frog_tic_stick_ready = true;
            frog_tic_center_tracking = false;
            frog_tic_test_cycles = 0u;
            frog_tic_move_cursor(directions[d]);
            size_t next = adjacent[d][start];
            CHECK(frog_tic_selected == next);
            // Holding longer does not repeat, even across a full second.
            frog_tic_test_cycles += 25000000u;
            frog_tic_move_cursor(directions[d]);
            CHECK(frog_tic_selected == next);
            // A near-complete center interval is interrupted by a deflection.
            frog_tic_move_cursor(FROG_INPUT_CENTER);
            frog_tic_test_cycles += FROG_TIC_CENTER_CYCLES - 1u;
            frog_tic_move_cursor(FROG_INPUT_CENTER);
            frog_tic_move_cursor(directions[d]);
            CHECK(frog_tic_selected == next);
            CHECK(!frog_tic_stick_ready);
            // A complete, uninterrupted center interval enables exactly one step.
            frog_tic_test_center();
            frog_tic_move_cursor(directions[d]);
            CHECK(frog_tic_selected == adjacent[d][next]);
        }
    }
    frog_tic_selected = 5u; // 6 -> 5 -> 4, with recentering across counter wrap.
    frog_tic_stick_ready = true;
    frog_tic_move_cursor(FROG_INPUT_LEFT);
    frog_tic_test_cycles = UINT32_MAX - 100u;
    frog_tic_move_cursor(FROG_INPUT_CENTER);
    frog_tic_test_cycles += FROG_TIC_CENTER_CYCLES - 1u;
    frog_tic_move_cursor(FROG_INPUT_CENTER);
    CHECK(!frog_tic_stick_ready); // Cycle-counter wrap is handled by subtraction.
    frog_tic_test_cycles += 1u;
    frog_tic_move_cursor(FROG_INPUT_CENTER);
    frog_tic_move_cursor(FROG_INPUT_LEFT);
    CHECK(frog_tic_selected == 3u);
    return true;
}

static bool test_tic_input_and_display(void)
{
    /* Keren, Backspace, n, Enter; Ada, Enter; 2, Enter. Real Set-2 + stdio. */
    const uint8_t name_input[] = {
        0x12,0x42,0xf0,0x42,0xf0,0x12, 0x24,0xf0,0x24,
        0x2d,0xf0,0x2d, 0x24,0xf0,0x24, 0x31,0xf0,0x31,
        0x66,0xf0,0x66, 0x31,0xf0,0x31, 0x5a,0xf0,0x5a,
        0x12,0x1c,0xf0,0x1c,0xf0,0x12, 0x23,0xf0,0x23,
        0x1c,0xf0,0x1c, 0x5a,0xf0,0x5a, 0x1e,0xf0,0x1e, 0x5a
    };
    for (unsigned source = 0u; source < 2u; ++source) {
        snake_test_keys_t keys = {name_input, sizeof(name_input), 0u};
        frog_scancode_source_config_t active = {snake_test_poll, NULL, &keys};
        frog_scancode_source_config_t empty = {NULL, NULL, NULL};
        frog_stdio_init_sources(source == 0u ? active : empty, source == 1u ? active : empty);
        CHECK(frog_tic_setup() == 2u);
        CHECK(strcmp(frog_tic_x_name, "Keren") == 0);
        CHECK(strcmp(frog_tic_o_name, "Ada") == 0);
    }
    char board[9] = {' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '};
    frog_tic_selected = 4u;
    frog_tic_stick_ready = true;
    frog_tic_move_cursor(FROG_INPUT_LEFT);
    CHECK(frog_tic_selected == 3u);
    frog_tic_move_cursor(FROG_INPUT_UP);
    CHECK(frog_tic_selected == 3u); // Holding/changing tilt cannot repeat.
    frog_tic_test_center();
    frog_tic_move_cursor(FROG_INPUT_UP);
    CHECK(frog_tic_selected == 0u);
    frog_tic_test_center();
    frog_tic_move_cursor(FROG_INPUT_LEFT);
    CHECK(frog_tic_selected == 0u); // Clamped at edge.
    frog_tic_test_center();
    frog_tic_move_cursor(FROG_INPUT_RIGHT);
    frog_tic_test_center();
    frog_tic_move_cursor(FROG_INPUT_DOWN);
    CHECK(frog_tic_selected == 4u);
    CHECK(frog_tic_choose_cell(board, 0, true) == 4u);
    for (char key = '1'; key <= '9'; ++key) {
        CHECK(frog_tic_choose_cell(board, key, true) == (size_t)(key - '1'));
    }
    board[4] = 'X';
    CHECK(frog_tic_choose_cell(board, 0, true) == 9u);
    CHECK(frog_tic_choose_cell(board, '5', false) == 9u);
    CHECK(frog_tic_choose_cell(board, 'a', false) == 9u);
    /* Exercise the real blocking move loop with keyboard and MMIO together. */
    const uint8_t digit[] = {0x16}; // key 1
    snake_test_keys_t move_keys = {digit, sizeof(digit), 0u};
    frog_scancode_source_config_t moves = {snake_test_poll, NULL, &move_keys};
    frog_scancode_source_config_t no_keys = {NULL, NULL, NULL};
    frog_keyboard_input_init_sources(&frog_tic_input, no_keys, moves);
    MMIO_WORD(FROG_MMIO_JOYSTICK_X_OFFSET) = 1350u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_Y_OFFSET) = 1360u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 0u;
    frog_directional_input_init(&frog_tic_joystick);
    frog_tic_selected = 2u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 1u;
    CHECK(frog_tic_wait_for_move(board) == 0u); // Digit wins simultaneous click.
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 0u;
    frog_directional_input_sample(&frog_tic_joystick);
    frog_tic_selected = 2u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 1u;
    CHECK(frog_tic_wait_for_move(board) == 2u); // Joystick-only click.
    for (size_t cell = 0u; cell < 9u; ++cell) {
        for (char mark = 'O'; mark <= 'X'; mark += 'X' - 'O') {
            frog_tic_selected = cell;
            frog_tic_draw_cell(cell, mark);
            unsigned count = 0u;
            for (size_t row = 7u + (cell / 3u) * 4u; row < 10u + (cell / 3u) * 4u; ++row) {
                for (size_t col = 24u + (cell % 3u) * 6u; col < 29u + (cell % 3u) * 6u; ++col) {
                    if (text_bytes[row * 80u + col] == (uint8_t)mark) ++count;
                }
            }
            CHECK(count == 1u);
            CHECK(text_bytes[(8u + cell / 3u * 4u) * 80u + 26u + cell % 3u * 6u] == (uint8_t)mark);
        }
    }
    return true;
}

static bool test_shared_directional_input(void)
{
    frog_directional_input_t first;
    frog_directional_input_t second;
    const char keys[] = "wWsSaAdD";
    const frog_input_direction_t directions[] = {
        FROG_INPUT_UP, FROG_INPUT_DOWN, FROG_INPUT_LEFT, FROG_INPUT_RIGHT
    };
    for (size_t i = 0u; i < 8u; ++i) {
        CHECK(frog_directional_input_key(keys[i]) == directions[i / 2u]);
    }
    CHECK(frog_directional_input_key('p') == FROG_INPUT_CENTER);
    CHECK(frog_directional_input_key(0) == FROG_INPUT_CENTER);
    MMIO_WORD(FROG_MMIO_JOYSTICK_X_OFFSET) = 1799u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_Y_OFFSET) = 1809u;
    CHECK(frog_directional_input_direction(FROG_INPUT_CENTER) == FROG_INPUT_CENTER);
    MMIO_WORD(FROG_MMIO_JOYSTICK_X_OFFSET) = 1800u;
    MMIO_WORD(FROG_MMIO_JOYSTICK_Y_OFFSET) = 1810u;
    CHECK(frog_directional_input_direction(FROG_INPUT_CENTER) == FROG_INPUT_RIGHT);
    for (size_t i = 0u; i < 4u; ++i) {
        CHECK(frog_directional_input_direction(directions[i]) == directions[i]);
    }
    MMIO_WORD(FROG_MMIO_JOYSTICK_X_OFFSET) = 900u;
    CHECK(frog_joystick_direction() == FROG_INPUT_LEFT);
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 1u;
    frog_directional_input_init(&first);
    frog_directional_input_init(&second);
    CHECK(first.button_pressed && !frog_directional_input_take_press(&first));
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 0u;
    frog_directional_input_sample(&first);
    frog_directional_input_sample(&second);
    CHECK(!first.button_pressed);
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 1u;
    frog_directional_input_sample(&first);
    frog_directional_input_sample(&second);
    MMIO_WORD(FROG_MMIO_JOYSTICK_STATUS_OFFSET) = 0u;
    CHECK(frog_directional_input_take_press(&first));
    CHECK(!frog_directional_input_take_press(&first));
    CHECK(frog_directional_input_take_press(&second));
    return true;
}

int main(void)
{
    if (!test_tic_stick_single_step() || !test_tic_input_and_display() || !test_shared_directional_input() || !test_snake_joystick() ||
        !test_snake_input_arbitration() || !test_mmio_basic() ||
        !test_vga_pixel_smoke() ||
        !test_console_demo() ||
        !test_fpga_demo_application_input_logic() ||
        !test_frog_welcome_board_demo() ||
        !test_tetris_deterministic_game_rules()) {
        return 1;
    }
    return 0;
}
