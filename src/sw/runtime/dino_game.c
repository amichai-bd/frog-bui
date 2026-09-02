#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

#define FROG_DINO_READY 0x44494e4fu
#define FROG_DINO_PLAYER_COLUMN 12u
#define FROG_DINO_GROUND_ROW 23u
#define FROG_DINO_CROUCH_GLYPH 1u
#define FROG_DINO_JUMP_GLYPH 2u
#define FROG_DINO_REED_GLYPH 3u
#ifndef FROG_DINO_TICK_DELAY
#define FROG_DINO_TICK_DELAY 0x00018000u
#endif

static const uint8_t frog_dino_jump_rows[] = {
    21u, 19u, 17u, 16u, 16u, 17u, 19u, 21u, 22u,
};

static const uint8_t frog_dino_crouch_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x00u, 0x42u, 0xa5u, 0x3cu, 0x7eu, 0xdbu, 0xffu,
    0x7eu, 0x3cu, 0x7eu, 0xdbu, 0x81u, 0xc3u, 0x00u, 0x00u,
};

static const uint8_t frog_dino_jump_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x42u, 0xa5u, 0x3cu, 0x7eu, 0xdbu, 0xffu, 0x7eu,
    0x3cu, 0x66u, 0x5au, 0x42u, 0x24u, 0x24u, 0x00u, 0x00u,
};

static const uint8_t frog_dino_reed_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x18u, 0x18u, 0x58u, 0xd8u, 0x1bu, 0x1au, 0x18u, 0x18u,
    0x18u, 0x18u, 0x18u, 0x18u, 0x18u, 0x3cu, 0x7eu, 0x00u,
};

typedef enum {
    FROG_DINO_ACTION_NONE,
    FROG_DINO_ACTION_START,
    FROG_DINO_ACTION_JUMP,
    FROG_DINO_ACTION_PAUSE,
    FROG_DINO_ACTION_RESTART,
    FROG_DINO_ACTION_QUIT,
} frog_dino_action_t;

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_dino_score;
volatile uint32_t frog_dino_best_score;

static frog_keyboard_input_t frog_dino_input;

static char frog_dino_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static frog_dino_action_t frog_dino_poll_action(void)
{
    frog_keyboard_event_t event;
    char value;

    if (frog_keyboard_input_poll(&frog_dino_input, &event) !=
            FROG_KEYBOARD_POLL_EVENT ||
        !event.pressed) {
        return FROG_DINO_ACTION_NONE;
    }
    if (event.key == FROG_KEY_SPACE) {
        return FROG_DINO_ACTION_JUMP;
    }
    if (event.key == FROG_KEY_ENTER) {
        return FROG_DINO_ACTION_START;
    }
    value = frog_dino_lower((char)event.ascii);
    if (value == 'w') {
        return FROG_DINO_ACTION_JUMP;
    }
    if (value == 'p') {
        return FROG_DINO_ACTION_PAUSE;
    }
    if (value == 'r') {
        return FROG_DINO_ACTION_RESTART;
    }
    if (value == 'q') {
        return FROG_DINO_ACTION_QUIT;
    }
    return FROG_DINO_ACTION_NONE;
}

static void frog_dino_install_art(void)
{
    (void)frog_vga_font_write_glyph(
        FROG_DINO_CROUCH_GLYPH, frog_dino_crouch_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_DINO_JUMP_GLYPH, frog_dino_jump_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_DINO_REED_GLYPH, frog_dino_reed_glyph
    );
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
    (void)frog_vga_text_write_string(2u, 50u, "SCORE ");
    (void)frog_vga_text_write_string(2u, 56u, digits);

    score = frog_dino_best_score;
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
    (void)frog_vga_text_write_string(2u, 63u, "BEST ");
    (void)frog_vga_text_write_string(2u, 68u, digits);
}

static void frog_dino_draw_scene(void)
{
    size_t column;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    (void)frog_vga_text_write_string(2u, 18u, "~ FROG RUNNER: LILY LEAP ~");
    (void)frog_vga_text_write_string(6u, 9u, ".  .     .");
    (void)frog_vga_text_write_string(10u, 52u, ".     .  .");
    (void)frog_vga_text_write_string(20u, 5u, "__      __       __");
    (void)frog_vga_text_write_string(
        27u, 19u, "SPACE / W: JUMP   P: PAUSE   R: RESTART   Q: QUIT"
    );
    for (column = 4u; column < 76u; ++column) {
        (void)frog_vga_text_write(FROG_DINO_GROUND_ROW, column, 0xc4u);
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
        frog_dino_action_t action = frog_dino_poll_action();

        if (action == FROG_DINO_ACTION_RESTART) {
            return true;
        }
        if (action == FROG_DINO_ACTION_QUIT) {
            return false;
        }
    }
}

static void frog_dino_draw_landing(void)
{
    frog_dino_draw_scene();
    frog_dino_draw_score(0u);
    (void)frog_vga_text_write(
        22u, FROG_DINO_PLAYER_COLUMN, FROG_DINO_CROUCH_GLYPH
    );
    frog_dino_draw_obstacle(66u, FROG_DINO_REED_GLYPH);
    (void)frog_vga_text_write_string(12u, 29u, "LILY LEAP READY");
    (void)frog_vga_text_write_string(14u, 27u, "PRESS ENTER TO START");
    (void)frog_vga_text_write_string(16u, 25u, "THE COURSE WAITS FOR YOU");
}

static bool frog_dino_wait_for_start(void)
{
    for (;;) {
        frog_dino_action_t action = frog_dino_poll_action();

        if (action == FROG_DINO_ACTION_START) {
            return true;
        }
        if (action == FROG_DINO_ACTION_QUIT) {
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
    (void)frog_vga_text_write(
        player_row, FROG_DINO_PLAYER_COLUMN, FROG_DINO_CROUCH_GLYPH
    );
    frog_dino_draw_obstacle(obstacle_column, FROG_DINO_REED_GLYPH);
    frog_ledr_write(1u);

    for (;;) {
        frog_dino_action_t action;
        uint8_t old_player_row = player_row;
        uint8_t old_obstacle_column = obstacle_column;

        while ((action = frog_dino_poll_action()) != FROG_DINO_ACTION_NONE) {
            if (action == FROG_DINO_ACTION_JUMP &&
                jump_index == sizeof(frog_dino_jump_rows)) {
                jump_index = 0u;
            } else if (action == FROG_DINO_ACTION_PAUSE) {
                paused = !paused;
            } else if (action == FROG_DINO_ACTION_RESTART) {
                return true;
            } else if (action == FROG_DINO_ACTION_QUIT) {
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
            if (frog_dino_score > frog_dino_best_score) {
                frog_dino_best_score = frog_dino_score;
            }
            frog_dino_draw_score(frog_dino_score);
            frog_ledr_write((frog_dino_score & 0x3ffu) | 1u);
        }

        (void)frog_vga_text_write(
            old_player_row, FROG_DINO_PLAYER_COLUMN, (uint8_t)' '
        );
        frog_dino_draw_obstacle(old_obstacle_column, (uint8_t)' ');
        (void)frog_vga_text_write(
            player_row,
            FROG_DINO_PLAYER_COLUMN,
            player_row == 22u ? FROG_DINO_CROUCH_GLYPH :
                                FROG_DINO_JUMP_GLYPH
        );
        frog_dino_draw_obstacle(obstacle_column, FROG_DINO_REED_GLYPH);

        if (obstacle_column == FROG_DINO_PLAYER_COLUMN && player_row >= 21u) {
            (void)frog_vga_text_write_string(
                14u, 26u, "CRASH!  R TO RESTART  Q TO QUIT"
            );
            frog_ledr_write(0x3ffu);
            return frog_dino_wait_for_restart();
        }
        frog_dino_delay();
    }
}

int main(void)
{
    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&frog_dino_input);
    frog_keyboard_input_clear(&frog_dino_input);
    frog_dino_install_art();
    frog_dino_best_score = 0u;
    frog_demo_signature = FROG_DINO_READY;
    for (;;) {
        frog_dino_draw_landing();
        if (!frog_dino_wait_for_start() || !frog_dino_run()) {
            frog_vga_text_clear();
            (void)frog_vga_text_write_string(
                14u, 26u, "FROG RUNNER STOPPED - R TO PLAY"
            );
            while (!frog_dino_wait_for_restart()) {
            }
        }
    }
}
