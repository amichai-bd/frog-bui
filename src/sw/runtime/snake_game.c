#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/directional_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

#define FROG_SNAKE_READY 0x534e414bu
#define FROG_SNAKE_LEFT 18u
#define FROG_SNAKE_TOP 4u
#define FROG_SNAKE_WIDTH 44u
#define FROG_SNAKE_HEIGHT 21u
#define FROG_SNAKE_MAX_LENGTH 96u
#define FROG_SNAKE_HEAD_RIGHT_GLYPH 1u
#define FROG_SNAKE_HEAD_LEFT_GLYPH 2u
#define FROG_SNAKE_HEAD_UP_GLYPH 3u
#define FROG_SNAKE_HEAD_DOWN_GLYPH 4u
#define FROG_SNAKE_BODY_GLYPH 5u
#define FROG_SNAKE_APPLE_A_GLYPH 6u
#define FROG_SNAKE_APPLE_B_GLYPH 7u
#define FROG_SNAKE_VERTICAL_DELAY_MULTIPLIER 2u
#ifndef FROG_SNAKE_TICK_DELAY
#define FROG_SNAKE_TICK_DELAY 0x00030000u
#endif

typedef struct {
    uint8_t x;
    uint8_t y;
} frog_snake_point_t;

typedef enum {
    FROG_SNAKE_UP,
    FROG_SNAKE_DOWN,
    FROG_SNAKE_LEFT_DIRECTION,
    FROG_SNAKE_RIGHT_DIRECTION
} frog_snake_direction_t;

/* Font bit zero is the leftmost pixel. Each head points and tongues forward. */
static const uint8_t frog_snake_head_right_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x00u, 0x1eu, 0x3fu, 0x3bu, 0x3fu, 0x7fu, 0xffu,
    0xbfu, 0x7fu, 0x3fu, 0x1eu, 0x00u, 0x00u, 0x00u, 0x00u,
};

static const uint8_t frog_snake_head_left_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x00u, 0x78u, 0xfcu, 0xdcu, 0xfcu, 0xfeu, 0xffu,
    0xfdu, 0xfeu, 0xfcu, 0x78u, 0x00u, 0x00u, 0x00u, 0x00u,
};

static const uint8_t frog_snake_head_up_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x14u, 0x08u, 0x1cu, 0x3eu, 0x7fu, 0x77u, 0x7fu, 0x7fu,
    0x3eu, 0x3eu, 0x1cu, 0x1cu, 0x08u, 0x00u, 0x00u, 0x00u,
};

static const uint8_t frog_snake_head_down_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x00u, 0x00u, 0x08u, 0x1cu, 0x1cu, 0x3eu, 0x3eu,
    0x7fu, 0x7fu, 0x77u, 0x7fu, 0x3eu, 0x1cu, 0x08u, 0x14u,
};

static const uint8_t frog_snake_body_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x00u, 0x18u, 0x3cu, 0x7eu, 0x7eu, 0x5au, 0x7eu,
    0x7eu, 0x5au, 0x7eu, 0x3cu, 0x18u, 0x00u, 0x00u, 0x00u,
};

static const uint8_t frog_snake_apple_a_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0x10u, 0x38u, 0x10u, 0x6cu, 0xfeu, 0xffu, 0xffu,
    0xffu, 0x7eu, 0x7eu, 0x3cu, 0x18u, 0x00u, 0x00u, 0x00u,
};

static const uint8_t frog_snake_apple_b_glyph[FROG_VGA_GLYPH_HEIGHT] = {
    0x10u, 0x38u, 0x10u, 0x00u, 0x6cu, 0xfeu, 0xffu, 0xffu,
    0xffu, 0x7eu, 0x7eu, 0x3cu, 0x18u, 0x00u, 0x00u, 0x00u,
};

static const frog_snake_point_t frog_snake_apples[] = {
    {8u, 5u}, {31u, 14u}, {20u, 8u}, {36u, 4u},
    {5u, 16u}, {27u, 2u}, {14u, 12u}, {39u, 17u},
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_snake_ticks;

static frog_keyboard_input_t frog_snake_input;
static frog_directional_input_t frog_snake_joystick;

static void frog_snake_install_art(void)
{
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_HEAD_RIGHT_GLYPH, frog_snake_head_right_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_HEAD_LEFT_GLYPH, frog_snake_head_left_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_HEAD_UP_GLYPH, frog_snake_head_up_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_HEAD_DOWN_GLYPH, frog_snake_head_down_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_BODY_GLYPH, frog_snake_body_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_APPLE_A_GLYPH, frog_snake_apple_a_glyph
    );
    (void)frog_vga_font_write_glyph(
        FROG_SNAKE_APPLE_B_GLYPH, frog_snake_apple_b_glyph
    );
}

static uint8_t frog_snake_head_glyph(frog_snake_direction_t direction)
{
    if (direction == FROG_SNAKE_UP) {
        return FROG_SNAKE_HEAD_UP_GLYPH;
    }
    if (direction == FROG_SNAKE_DOWN) {
        return FROG_SNAKE_HEAD_DOWN_GLYPH;
    }
    if (direction == FROG_SNAKE_LEFT_DIRECTION) {
        return FROG_SNAKE_HEAD_LEFT_GLYPH;
    }
    return FROG_SNAKE_HEAD_RIGHT_GLYPH;
}

static void frog_snake_write_at(uint8_t x, uint8_t y, uint8_t value)
{
    (void)frog_vga_text_write(
        FROG_SNAKE_TOP + (size_t)y,
        FROG_SNAKE_LEFT + (size_t)x,
        value
    );
}

static void frog_snake_write_score(size_t length)
{
    char value[4];
    size_t tens = 0u;

    while (length >= 10u && tens < 9u) {
        length -= 10u;
        ++tens;
    }
    value[0] = (char)('0' + tens);
    value[1] = (char)('0' + length);
    value[2] = '\0';
    (void)frog_vga_text_write_string(1u, 62u, "SCORE ");
    (void)frog_vga_text_write_string(1u, 68u, value);
}

static void frog_snake_draw_frame(void)
{
    uint8_t x;
    uint8_t y;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    (void)frog_vga_text_write_string(1u, 22u, "~ FROG SNAKE: POND PATROL ~");
    (void)frog_vga_text_write_string(
        27u, 18u, "JOYSTICK/WASD: MOVE  CLICK/P: PAUSE  R: RESTART  Q: QUIT"
    );
    (void)frog_vga_text_write_string(
        29u, 24u, "RELAXED SPEED - PIXEL-BALANCED MOTION"
    );
    for (x = 0u; x < FROG_SNAKE_WIDTH; ++x) {
        frog_snake_write_at(x, 0u, (uint8_t)'#');
        frog_snake_write_at(x, FROG_SNAKE_HEIGHT - 1u, (uint8_t)'#');
    }
    for (y = 1u; y + 1u < FROG_SNAKE_HEIGHT; ++y) {
        frog_snake_write_at(0u, y, (uint8_t)'#');
        frog_snake_write_at(FROG_SNAKE_WIDTH - 1u, y, (uint8_t)'#');
    }
}

static bool frog_snake_read_character(char *character)
{
    frog_keyboard_event_t event;
    while (frog_keyboard_input_poll(&frog_snake_input, &event) ==
           FROG_KEYBOARD_POLL_EVENT) {
        if (frog_console_input_feed_event(&event, character)) return true;
    }
    return false;
}

static char frog_snake_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

typedef struct {
    frog_input_direction_t direction;
    char command;
    bool toggle_pause;
} frog_snake_controls_t;

/* Last keyboard direction this tick wins; otherwise use the current tilt. */
static frog_snake_controls_t frog_snake_read_controls(void)
{
    frog_snake_controls_t controls = {0, 0, false};
    char value;

    while (frog_snake_read_character(&value)) {
        value = frog_snake_lower(value);
        frog_input_direction_t requested = frog_directional_input_key(value);
        if (requested != FROG_INPUT_CENTER) {
            controls.direction = requested;
        } else if (value == 'p') {
            controls.toggle_pause = true;
        } else if (value == 'r' || value == 'q') {
            controls.command = value;
            break;
        }
    }
    if (frog_directional_input_take_press(&frog_snake_joystick)) controls.toggle_pause = true;
    controls.direction = frog_directional_input_direction(controls.direction);
    return controls;
}

/* Apply one request against the last movement, never an intermediate turn. */
static frog_snake_direction_t frog_snake_turn(
    frog_snake_direction_t current, frog_input_direction_t requested
)
{
    if (requested == FROG_INPUT_UP && current != FROG_SNAKE_DOWN) return FROG_SNAKE_UP;
    if (requested == FROG_INPUT_DOWN && current != FROG_SNAKE_UP) return FROG_SNAKE_DOWN;
    if (requested == FROG_INPUT_LEFT && current != FROG_SNAKE_RIGHT_DIRECTION) {
        return FROG_SNAKE_LEFT_DIRECTION;
    }
    if (requested == FROG_INPUT_RIGHT && current != FROG_SNAKE_LEFT_DIRECTION) {
        return FROG_SNAKE_RIGHT_DIRECTION;
    }
    return current;
}

static bool frog_snake_point_used(
    const frog_snake_point_t *snake,
    size_t length,
    frog_snake_point_t point
)
{
    size_t index;

    for (index = 0u; index < length; ++index) {
        if (snake[index].x == point.x && snake[index].y == point.y) {
            return true;
        }
    }
    return false;
}

static frog_snake_point_t frog_snake_next_apple(
    const frog_snake_point_t *snake,
    size_t length,
    size_t *apple_index
)
{
    size_t attempts;

    for (attempts = 0u;
         attempts < sizeof(frog_snake_apples) / sizeof(frog_snake_apples[0]);
         ++attempts) {
        frog_snake_point_t point = frog_snake_apples[*apple_index];

        ++(*apple_index);
        if (*apple_index ==
            sizeof(frog_snake_apples) / sizeof(frog_snake_apples[0])) {
            *apple_index = 0u;
        }
        if (!frog_snake_point_used(snake, length, point)) {
            return point;
        }
    }
    return (frog_snake_point_t){2u, 2u};
}

static void frog_snake_delay(frog_snake_direction_t direction)
{
    volatile uint32_t delay;
    uint32_t limit = FROG_SNAKE_TICK_DELAY;

    /* VGA cells are 8x16 pixels, so a row travels twice a column's distance. */
    if (direction == FROG_SNAKE_UP || direction == FROG_SNAKE_DOWN) {
        limit *= FROG_SNAKE_VERTICAL_DELAY_MULTIPLIER;
    }

    for (delay = 0u; delay < limit; ++delay) {
        if ((delay & 1023u) == 0u) frog_directional_input_sample(&frog_snake_joystick);
        __asm__ volatile ("" ::: "memory");
    }
}

static bool frog_snake_wait_for_restart(void)
{
    char value;

    for (;;) {
        if (frog_directional_input_take_press(&frog_snake_joystick)) return true;
        if (frog_snake_read_character(&value)) {
            value = frog_snake_lower(value);
            if (value == 'r') {
                return true;
            }
            if (value == 'q') {
                return false;
            }
        }
    }
}

static void frog_snake_draw_landing(void)
{
    frog_snake_draw_frame();
    (void)frog_vga_text_write_string(11u, 29u, "POND PATROL READY");
    (void)frog_vga_text_write_string(13u, 27u, "CLICK STICK / ENTER TO START");
    (void)frog_vga_text_write_string(15u, 24u, "THE SNAKE WILL WAIT FOR YOU");
}

static bool frog_snake_wait_for_start(void)
{
    for (;;) {
        frog_keyboard_event_t event;

        if (frog_directional_input_take_press(&frog_snake_joystick)) return true;
        if (frog_keyboard_input_poll(&frog_snake_input, &event) !=
                FROG_KEYBOARD_POLL_EVENT ||
            !event.pressed) {
            continue;
        }
        if (event.key == FROG_KEY_ENTER) {
            return true;
        }
        if (frog_snake_lower((char)event.ascii) == 'q') {
            return false;
        }
    }
}

static bool frog_snake_run(void)
{
    frog_snake_point_t snake[FROG_SNAKE_MAX_LENGTH];
    frog_snake_point_t apple;
    frog_snake_direction_t direction = FROG_SNAKE_RIGHT_DIRECTION;
    size_t length = 4u;
    size_t apple_index = 0u;
    bool paused = false;

    snake[0] = (frog_snake_point_t){12u, 10u};
    snake[1] = (frog_snake_point_t){11u, 10u};
    snake[2] = (frog_snake_point_t){10u, 10u};
    snake[3] = (frog_snake_point_t){9u, 10u};
    frog_snake_draw_frame();
    for (size_t index = 0u; index < length; ++index) {
        frog_snake_write_at(
            snake[index].x, snake[index].y,
            index == 0u ? frog_snake_head_glyph(direction) :
                          FROG_SNAKE_BODY_GLYPH
        );
    }
    apple = frog_snake_next_apple(snake, length, &apple_index);
    frog_snake_write_at(apple.x, apple.y, FROG_SNAKE_APPLE_A_GLYPH);
    frog_snake_write_score(length - 4u);
    frog_ledr_write(1u);

    for (;;) {
        frog_snake_controls_t controls = frog_snake_read_controls();
        frog_snake_point_t next = snake[0];
        frog_snake_point_t old_tail = snake[length - 1u];
        bool grow;
        size_t index;

        if (controls.command == 'r') return true;
        if (controls.command == 'q') return false;
        if (controls.toggle_pause) paused = !paused;
        (void)frog_vga_text_write_string(2u, 30u,
            paused ? "PAUSED - CLICK TO RESUME" : "                       ");
        if (paused) {
            frog_snake_delay(direction);
            continue;
        }
        direction = frog_snake_turn(direction, controls.direction);

        if (direction == FROG_SNAKE_UP) {
            --next.y;
        } else if (direction == FROG_SNAKE_DOWN) {
            ++next.y;
        } else if (direction == FROG_SNAKE_LEFT_DIRECTION) {
            --next.x;
        } else {
            ++next.x;
        }
        grow = next.x == apple.x && next.y == apple.y &&
               length < FROG_SNAKE_MAX_LENGTH;
        if (next.x == 0u || next.x + 1u == FROG_SNAKE_WIDTH ||
            next.y == 0u || next.y + 1u == FROG_SNAKE_HEIGHT ||
            frog_snake_point_used(snake, grow ? length : length - 1u, next)) {
            (void)frog_vga_text_write_string(
                14u, 28u, "GAME OVER - R TO RESTART / CLICK"
            );
            frog_ledr_write(0x3ffu);
            return frog_snake_wait_for_restart();
        }

        if (grow) {
            ++length;
        }
        for (index = length - 1u; index != 0u; --index) {
            snake[index] = snake[index - 1u];
        }
        snake[0] = next;
        frog_snake_write_at(
            snake[1].x, snake[1].y, FROG_SNAKE_BODY_GLYPH
        );
        frog_snake_write_at(
            snake[0].x, snake[0].y, frog_snake_head_glyph(direction)
        );
        if (!grow) {
            frog_snake_write_at(old_tail.x, old_tail.y, (uint8_t)' ');
        } else {
            apple = frog_snake_next_apple(snake, length, &apple_index);
            frog_snake_write_at(apple.x, apple.y, FROG_SNAKE_APPLE_A_GLYPH);
            frog_snake_write_score(length - 4u);
            frog_ledr_write((uint32_t)length & 0x3ffu);
        }
        ++frog_snake_ticks;
        frog_snake_write_at(
            apple.x,
            apple.y,
            (frog_snake_ticks & 1u) == 0u ? FROG_SNAKE_APPLE_A_GLYPH :
                                           FROG_SNAKE_APPLE_B_GLYPH
        );
        frog_snake_delay(direction);
    }
}

int main(void)
{
    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&frog_snake_input);
    frog_keyboard_input_clear(&frog_snake_input);
    frog_snake_install_art();
    frog_snake_ticks = 0u;
    // Deployment with SW held must wait for a fresh release/press.
    frog_directional_input_init(&frog_snake_joystick);
    frog_demo_signature = FROG_SNAKE_READY;
    for (;;) {
        frog_snake_draw_landing();
        if (!frog_snake_wait_for_start() || !frog_snake_run()) {
            frog_vga_text_clear();
            (void)frog_vga_text_write_string(
                14u, 27u, "FROG SNAKE STOPPED - R TO PLAY"
            );
            while (!frog_snake_wait_for_restart()) {
            }
        }
    }
}
