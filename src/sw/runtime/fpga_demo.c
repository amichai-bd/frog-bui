#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>

#define FROG_FPGA_DEMO_READY 0x46504741u
#define FROG_FPGA_DEMO_WAITING 0x001u
#define FROG_FPGA_DEMO_WAITING_HEARTBEAT 0x101u
#define FROG_FPGA_DEMO_HEARTBEAT_PERIOD 0x00020000u
#ifndef FROG_FPGA_DEMO_LED_PARTY_DELAY
#define FROG_FPGA_DEMO_LED_PARTY_DELAY 0x00040000u
#endif

#define FROG_FPGA_DEMO_WELCOME_ROW 6u
#define FROG_FPGA_DEMO_WELCOME_COLUMN 27u
#define FROG_FPGA_DEMO_QUESTION_ROW 8u
#define FROG_FPGA_DEMO_QUESTION_COLUMN 26u
#define FROG_FPGA_DEMO_QUESTION_WIDTH 30u
#define FROG_FPGA_DEMO_INPUT_ROW 10u
#define FROG_FPGA_DEMO_INPUT_LABEL_COLUMN 30u
#define FROG_FPGA_DEMO_INPUT_COLUMN 37u
#define FROG_FPGA_DEMO_INPUT_WIDTH 10u
#define FROG_FPGA_DEMO_FEEDBACK_ROW 12u
#define FROG_FPGA_DEMO_FEEDBACK_COLUMN 26u
#define FROG_FPGA_DEMO_FEEDBACK_WIDTH 30u
#define FROG_FPGA_DEMO_INSTRUCTION_ROW 14u
#define FROG_FPGA_DEMO_INSTRUCTION_COLUMN 25u
#define FROG_FPGA_DEMO_MODE_ROW 16u
#define FROG_FPGA_DEMO_MODE_COLUMN 30u
#define FROG_FPGA_DEMO_STATS_ROW 18u
#define FROG_FPGA_DEMO_STATS_COLUMN 29u
#define FROG_FPGA_DEMO_INPUT_CAPACITY 10u

#define FROG_FPGA_DEMO_WELCOME "WELCOME TO FROG MATH GAME!"
#define FROG_FPGA_DEMO_INITIAL "SEND APPLICATION INPUT"
#define FROG_FPGA_DEMO_MENU "START GAME? Y/N"
#define FROG_FPGA_DEMO_INPUT_LABEL "INPUT: "
#define FROG_FPGA_DEMO_INSTRUCTION "TYPE Q DURING GAME TO EXIT"
#define FROG_FPGA_DEMO_INPUT_READY "PS2 / UART INPUT READY"
#define FROG_FPGA_DEMO_WRONG "WRONG, TRY AGAIN."
#define FROG_FPGA_DEMO_CORRECT "CORRECT! LED PARTY!"
#define FROG_FPGA_DEMO_EXITED "GAME EXITED - PRESS Y"

typedef struct {
    const char *prompt;
    const char *answer;
} frog_fpga_demo_question_t;

static const frog_fpga_demo_question_t frog_fpga_demo_questions[] = {
    {"WHAT IS 2 + 2?", "4"},
    {"WHAT IS 7 * 8?", "56"},
    {"WHAT IS 100 - 37?", "63"},
    {"WHAT IS 12 * 12?", "144"},
    {"WHAT IS 25 * 12?", "300"},
    {"WHAT IS 144 + 256?", "400"},
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_demo_input_count;
volatile uint32_t frog_demo_last_input;
volatile uint32_t frog_demo_run_counter;
volatile uint32_t frog_demo_solved;
volatile uint32_t frog_demo_streak;
static frog_keyboard_input_t frog_fpga_demo_input;

static void frog_fpga_demo_write_two_digits(
    uint32_t row,
    uint32_t column,
    uint32_t value
)
{
    uint8_t tens = 0u;

    if (value > 99u) {
        value = 99u;
    }
    while (value >= 10u) {
        value -= 10u;
        ++tens;
    }
    (void)frog_vga_text_write(
        row, column, (uint8_t)('0' + tens)
    );
    (void)frog_vga_text_write(
        row, column + 1u, (uint8_t)('0' + value)
    );
}

static void frog_fpga_demo_draw_stats(void)
{
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_STATS_ROW,
        FROG_FPGA_DEMO_STATS_COLUMN,
        "SOLVED 00  STREAK 00"
    );
    frog_fpga_demo_write_two_digits(
        FROG_FPGA_DEMO_STATS_ROW,
        FROG_FPGA_DEMO_STATS_COLUMN + 7u,
        frog_demo_solved
    );
    frog_fpga_demo_write_two_digits(
        FROG_FPGA_DEMO_STATS_ROW,
        FROG_FPGA_DEMO_STATS_COLUMN + 18u,
        frog_demo_streak
    );
}

static void frog_fpga_demo_clear_field(
    uint32_t row,
    uint32_t column,
    uint32_t width
)
{
    uint32_t index;

    for (index = 0u; index < width; ++index) {
        (void)frog_vga_text_write(row, column + index, (uint8_t)' ');
    }
}

static void frog_fpga_demo_write_field(
    uint32_t row,
    uint32_t column,
    uint32_t width,
    const char *text
)
{
    frog_fpga_demo_clear_field(row, column, width);
    (void)frog_vga_text_write_string(row, column, text);
}

static void frog_fpga_demo_show_input(const char *text)
{
    frog_fpga_demo_clear_field(
        FROG_FPGA_DEMO_INPUT_ROW,
        FROG_FPGA_DEMO_INPUT_COLUMN,
        FROG_FPGA_DEMO_INPUT_WIDTH
    );
    if (text[0] == '\0') {
        (void)frog_vga_text_write(
            FROG_FPGA_DEMO_INPUT_ROW,
            FROG_FPGA_DEMO_INPUT_COLUMN,
            (uint8_t)'_'
        );
    } else {
        (void)frog_vga_text_write_string(
            FROG_FPGA_DEMO_INPUT_ROW,
            FROG_FPGA_DEMO_INPUT_COLUMN,
            text
        );
    }
}

static void frog_fpga_demo_show_feedback(const char *text)
{
    frog_fpga_demo_write_field(
        FROG_FPGA_DEMO_FEEDBACK_ROW,
        FROG_FPGA_DEMO_FEEDBACK_COLUMN,
        FROG_FPGA_DEMO_FEEDBACK_WIDTH,
        text
    );
}

static void frog_fpga_demo_show_question(const char *text)
{
    frog_fpga_demo_write_field(
        FROG_FPGA_DEMO_QUESTION_ROW,
        FROG_FPGA_DEMO_QUESTION_COLUMN,
        FROG_FPGA_DEMO_QUESTION_WIDTH,
        text
    );
    frog_fpga_demo_show_input("");
    frog_fpga_demo_show_feedback("");
}

static void frog_fpga_demo_show_input_status(void)
{
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_MODE_ROW,
        FROG_FPGA_DEMO_MODE_COLUMN,
        FROG_FPGA_DEMO_INPUT_READY
    );
}

static void frog_fpga_demo_initialize(void)
{
    uint32_t row;
    uint32_t column;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    for (column = 20u; column <= 59u; ++column) {
        (void)frog_vga_text_write(4u, column, (uint8_t)'-');
        (void)frog_vga_text_write(20u, column, (uint8_t)'-');
    }
    (void)frog_vga_text_write_string(4u, 31u, " FROG MATH POND ");
    (void)frog_vga_text_write(4u, 20u, (uint8_t)'+');
    (void)frog_vga_text_write(4u, 59u, (uint8_t)'+');
    (void)frog_vga_text_write(20u, 20u, (uint8_t)'+');
    (void)frog_vga_text_write(20u, 59u, (uint8_t)'+');
    for (row = 5u; row < 20u; ++row) {
        (void)frog_vga_text_write(row, 20u, (uint8_t)'|');
        (void)frog_vga_text_write(row, 59u, (uint8_t)'|');
    }
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_WELCOME_ROW,
        FROG_FPGA_DEMO_WELCOME_COLUMN,
        FROG_FPGA_DEMO_WELCOME
    );
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_INPUT_ROW,
        FROG_FPGA_DEMO_INPUT_LABEL_COLUMN,
        FROG_FPGA_DEMO_INPUT_LABEL
    );
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_INSTRUCTION_ROW,
        FROG_FPGA_DEMO_INSTRUCTION_COLUMN,
        FROG_FPGA_DEMO_INSTRUCTION
    );
    frog_fpga_demo_show_question(FROG_FPGA_DEMO_INITIAL);
    frog_fpga_demo_show_input_status();
    frog_demo_input_count = 0u;
    frog_demo_last_input = 0u;
    frog_demo_run_counter = 0u;
    frog_demo_solved = 0u;
    frog_demo_streak = 0u;
    frog_fpga_demo_draw_stats();
    frog_demo_signature = FROG_FPGA_DEMO_READY;
    frog_ledr_write(FROG_FPGA_DEMO_WAITING);
}

static void frog_fpga_demo_waiting_tick(uint32_t *heartbeat)
{
    ++(*heartbeat);
    ++frog_demo_run_counter;
    if (*heartbeat == FROG_FPGA_DEMO_HEARTBEAT_PERIOD) {
        frog_ledr_write(
            (frog_ledr_read() == FROG_FPGA_DEMO_WAITING) ?
            FROG_FPGA_DEMO_WAITING_HEARTBEAT : FROG_FPGA_DEMO_WAITING
        );
        *heartbeat = 0u;
    }
}

static void frog_fpga_demo_wait_for_character(
    uint32_t *heartbeat,
    uint8_t *value
)
{
    frog_keyboard_event_t event;
    char character;

    for (;;) {
        frog_keyboard_poll_result_t result =
            frog_keyboard_input_poll(&frog_fpga_demo_input, &event);

        if (result == FROG_KEYBOARD_POLL_EVENT &&
            frog_console_input_feed_event(&event, &character)) {
            *value = (uint8_t)character;
            frog_demo_last_input = *value;
            ++frog_demo_input_count;
            return;
        }
        if (result == FROG_KEYBOARD_POLL_ERROR) {
            frog_keyboard_input_clear(&frog_fpga_demo_input);
        }
        frog_fpga_demo_waiting_tick(heartbeat);
    }
}

static void frog_fpga_demo_read_line(
    uint32_t *heartbeat,
    char *buffer,
    size_t capacity
)
{
    size_t length = 0u;

    buffer[0] = '\0';
    frog_fpga_demo_show_input(buffer);
    for (;;) {
        uint8_t value;

        frog_fpga_demo_wait_for_character(heartbeat, &value);
        if (value == (uint8_t)'\r' || value == (uint8_t)'\n') {
            if (length != 0u) {
                return;
            }
            continue;
        }
        if (value == 0x08u || value == 0x7fu) {
            if (length != 0u) {
                --length;
                buffer[length] = '\0';
                frog_fpga_demo_show_input(buffer);
            }
            continue;
        }
        if (value < 0x20u || value > 0x7eu) {
            continue;
        }
        if (length + 1u < capacity) {
            buffer[length++] = (char)value;
            buffer[length] = '\0';
            frog_fpga_demo_show_input(buffer);
        }
    }
}

static bool frog_fpga_demo_text_equal(const char *left, const char *right)
{
    while (*left != '\0' && *right != '\0') {
        if (*left != *right) {
            return false;
        }
        ++left;
        ++right;
    }
    return *left == *right;
}

static char frog_fpga_demo_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static void frog_fpga_demo_delay(void)
{
    uint32_t count;

    for (count = 0u; count < FROG_FPGA_DEMO_LED_PARTY_DELAY; ++count) {
        ++frog_demo_run_counter;
    }
}

static void frog_fpga_demo_led_party(void)
{
    uint32_t led;

    for (led = 0u; led < 10u; ++led) {
        frog_ledr_write(1u << led);
        frog_fpga_demo_delay();
        frog_ledr_write(0u);
        frog_fpga_demo_delay();
    }
    frog_ledr_write(FROG_FPGA_DEMO_WAITING);
}

static void frog_fpga_demo_run_game(uint32_t *heartbeat)
{
    char input[FROG_FPGA_DEMO_INPUT_CAPACITY];
    size_t question_index = 0u;

    frog_fpga_demo_show_question(FROG_FPGA_DEMO_MENU);

    for (;;) {
        frog_fpga_demo_read_line(heartbeat, input, sizeof(input));

        if (frog_fpga_demo_lower(input[0]) == 'y') {
            break;
        }
        if (frog_fpga_demo_lower(input[0]) == 'n' ||
            frog_fpga_demo_lower(input[0]) == 'q') {
            frog_fpga_demo_show_feedback(FROG_FPGA_DEMO_EXITED);
            continue;
        }
        frog_fpga_demo_show_feedback("PLEASE TYPE YES OR NO");
    }

    for (;;) {
        const frog_fpga_demo_question_t *question =
            &frog_fpga_demo_questions[question_index];

        frog_fpga_demo_show_question(question->prompt);
        for (;;) {
            frog_fpga_demo_read_line(heartbeat, input, sizeof(input));
            if (frog_fpga_demo_lower(input[0]) == 'q') {
                frog_fpga_demo_show_question(FROG_FPGA_DEMO_MENU);
                frog_fpga_demo_show_feedback(FROG_FPGA_DEMO_EXITED);
                return;
            }
            if (!frog_fpga_demo_text_equal(input, question->answer)) {
                frog_demo_streak = 0u;
                frog_fpga_demo_draw_stats();
                frog_fpga_demo_show_feedback(FROG_FPGA_DEMO_WRONG);
                continue;
            }

            ++frog_demo_solved;
            ++frog_demo_streak;
            frog_fpga_demo_draw_stats();
            frog_fpga_demo_show_feedback(FROG_FPGA_DEMO_CORRECT);
            frog_fpga_demo_led_party();
            break;
        }
        ++question_index;
        if (question_index ==
            sizeof(frog_fpga_demo_questions) /
            sizeof(frog_fpga_demo_questions[0])) {
            question_index = 0u;
        }
    }
}

int main(void)
{
    uint32_t heartbeat = 0u;

    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&frog_fpga_demo_input);
    frog_keyboard_input_clear(&frog_fpga_demo_input);
    frog_fpga_demo_initialize();

    for (;;) {
        frog_fpga_demo_run_game(&heartbeat);
        frog_fpga_demo_show_question(FROG_FPGA_DEMO_INITIAL);
    }
}
