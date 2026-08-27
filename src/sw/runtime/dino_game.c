#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/mmio.h>
#include <frog/uart.h>
#include <frog/vga_text.h>

#define FROG_DINO_READY 0x44494e4fu
#define FROG_DINO_PLAYER_COLUMN 12u
#define FROG_DINO_GROUND_ROW 23u
#ifndef FROG_DINO_TICK_DELAY
#define FROG_DINO_TICK_DELAY 0x00018000u
#endif

static const uint8_t frog_dino_jump_rows[] = {
    21u, 19u, 17u, 16u, 16u, 17u, 19u, 21u, 22u,
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_dino_score;

static frog_console_input_t frog_dino_input;

static bool frog_dino_read_character(char *character)
{
    if (frog_uart_active() && frog_uart_rx_ready()) {
        *character = (char)frog_uart_getc();
        return true;
    }
    return frog_console_input_poll_ps2(
        &frog_dino_input, character, 1u
    ) == 1u;
}

static char frog_dino_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static void frog_dino_delay(void)
{
    volatile uint32_t delay;

    for (delay = 0u; delay < FROG_DINO_TICK_DELAY; ++delay) {
        __asm__ volatile ("" ::: "memory");
    }
}

static void frog_dino_draw_score(uint32_t score)
{
    char digits[5];
    uint32_t place;
    size_t index;

    if (score > 9999u) {
        score = 9999u;
    }
    place = 1000u;
    for (index = 0u; index < 4u; ++index) {
        uint8_t digit = 0u;

        while (score >= place) {
            score -= place;
            ++digit;
        }
        digits[index] = (char)('0' + digit);
        place = place == 1000u ? 100u : place == 100u ? 10u : 1u;
    }
    digits[4] = '\0';
    (void)frog_vga_text_write_string(2u, 57u, "SCORE ");
    (void)frog_vga_text_write_string(2u, 63u, digits);
}

static void frog_dino_draw_scene(void)
{
    size_t column;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0eu, 0x01u);
    (void)frog_vga_text_write_string(2u, 27u, "FROG RUNNER");
    (void)frog_vga_text_write_string(6u, 9u, "o        o");
    (void)frog_vga_text_write_string(10u, 52u, "o       o");
    (void)frog_vga_text_write_string(
        27u, 19u, "SPACE / W: JUMP   P: PAUSE   R: RESTART   Q: QUIT"
    );
    for (column = 4u; column < 76u; ++column) {
        (void)frog_vga_text_write(FROG_DINO_GROUND_ROW, column, (uint8_t)'-');
    }
}

static void frog_dino_draw_obstacle(uint8_t column, uint8_t value)
{
    (void)frog_vga_text_write(21u, column, value);
    (void)frog_vga_text_write(22u, column, value);
}

static bool frog_dino_wait_for_restart(void)
{
    for (;;) {
        char value;

        if (!frog_dino_read_character(&value)) {
            continue;
        }
        value = frog_dino_lower(value);
        if (value == 'r') {
            return true;
        }
        if (value == 'q') {
            return false;
        }
    }
}

static bool frog_dino_run(void)
{
    uint8_t player_row = 22u;
    uint8_t obstacle_column = 70u;
    size_t jump_index = sizeof(frog_dino_jump_rows);
    uint32_t gap_cycle = 0u;
    bool paused = false;

    frog_dino_score = 0u;
    frog_dino_draw_scene();
    frog_dino_draw_score(0u);
    (void)frog_vga_text_write(player_row, FROG_DINO_PLAYER_COLUMN, (uint8_t)'F');
    frog_dino_draw_obstacle(obstacle_column, (uint8_t)'#');
    frog_ledr_write(1u);
    (void)frog_uart_puts_if_active(
        "\r\nFROG Runner ready. Press Space or W to jump.\r\n"
    );

    for (;;) {
        char value;
        uint8_t old_player_row = player_row;
        uint8_t old_obstacle_column = obstacle_column;

        while (frog_dino_read_character(&value)) {
            value = frog_dino_lower(value);
            if ((value == ' ' || value == 'w') &&
                jump_index == sizeof(frog_dino_jump_rows)) {
                jump_index = 0u;
            } else if (value == 'p') {
                paused = !paused;
            } else if (value == 'r') {
                return true;
            } else if (value == 'q') {
                return false;
            }
        }
        if (paused) {
            frog_dino_delay();
            continue;
        }

        if (jump_index < sizeof(frog_dino_jump_rows)) {
            player_row = frog_dino_jump_rows[jump_index];
            ++jump_index;
        } else {
            player_row = 22u;
        }
        if (obstacle_column > 4u) {
            --obstacle_column;
        } else {
            obstacle_column = (uint8_t)(68u + (gap_cycle & 7u));
            ++gap_cycle;
            ++frog_dino_score;
            frog_dino_draw_score(frog_dino_score);
            frog_ledr_write((frog_dino_score & 0x3ffu) | 1u);
        }

        (void)frog_vga_text_write(
            old_player_row, FROG_DINO_PLAYER_COLUMN, (uint8_t)' '
        );
        frog_dino_draw_obstacle(old_obstacle_column, (uint8_t)' ');
        (void)frog_vga_text_write(
            player_row, FROG_DINO_PLAYER_COLUMN, (uint8_t)'F'
        );
        frog_dino_draw_obstacle(obstacle_column, (uint8_t)'#');

        if (obstacle_column == FROG_DINO_PLAYER_COLUMN && player_row >= 21u) {
            (void)frog_vga_text_write_string(
                14u, 26u, "CRASH!  R TO RESTART  Q TO QUIT"
            );
            frog_ledr_write(0x3ffu);
            (void)frog_uart_puts_if_active(
                "Runner: crash. Press R to restart or Q to quit.\r\n"
            );
            return frog_dino_wait_for_restart();
        }
        frog_dino_delay();
    }
}

int main(void)
{
    frog_console_input_init(&frog_dino_input);
    frog_uart_clear_rx();
    frog_uart_clear_errors();
    frog_demo_signature = FROG_DINO_READY;
    while (frog_dino_run()) {
    }
    frog_vga_text_clear();
    (void)frog_vga_text_write_string(14u, 26u, "FROG RUNNER STOPPED - R TO PLAY");
    for (;;) {
        if (frog_dino_wait_for_restart()) {
            while (frog_dino_run()) {
            }
        }
    }
}
