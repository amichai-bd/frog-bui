#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/mmio.h>
#include <frog/uart.h>
#include <frog/vga_text.h>

#define FROG_SNAKE_READY 0x534e414bu
#define FROG_SNAKE_LEFT 18u
#define FROG_SNAKE_TOP 4u
#define FROG_SNAKE_WIDTH 44u
#define FROG_SNAKE_HEIGHT 21u
#define FROG_SNAKE_MAX_LENGTH 96u
#ifndef FROG_SNAKE_INITIAL_TICK_DELAY
#define FROG_SNAKE_INITIAL_TICK_DELAY 0x00300000u
#endif
#ifndef FROG_SNAKE_TICK_SPEEDUP
#define FROG_SNAKE_TICK_SPEEDUP 0x00018000u
#endif
#ifndef FROG_SNAKE_MIN_TICK_DELAY
#define FROG_SNAKE_MIN_TICK_DELAY 0x00060000u
#endif
#if FROG_SNAKE_INITIAL_TICK_DELAY <= FROG_SNAKE_MIN_TICK_DELAY
#error "Snake initial tick delay must be greater than its minimum"
#endif
#if FROG_SNAKE_TICK_SPEEDUP == 0u
#error "Snake tick speedup must be nonzero"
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

static const frog_snake_point_t frog_snake_apples[] = {
    {8u, 5u}, {31u, 14u}, {20u, 8u}, {36u, 4u},
    {5u, 16u}, {27u, 2u}, {14u, 12u}, {39u, 17u},
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_snake_ticks;

static frog_console_input_t frog_snake_input;

static void frog_snake_write_at(uint8_t x, uint8_t y, uint8_t value)
{
    (void)frog_vga_text_write(
        FROG_SNAKE_TOP + (size_t)y,
        FROG_SNAKE_LEFT + (size_t)x,
        value
    );
}

static void frog_snake_write_two_digits(
    size_t row,
    size_t column,
    size_t number
)
{
    char value[4];
    size_t tens = 0u;

    while (number >= 10u && tens < 9u) {
        number -= 10u;
        ++tens;
    }
    value[0] = (char)('0' + tens);
    value[1] = (char)('0' + number);
    value[2] = '\0';
    (void)frog_vga_text_write_string(row, column, value);
}

static void frog_snake_write_status(size_t score, size_t speed_level)
{
    (void)frog_vga_text_write_string(1u, 36u, "SCORE ");
    frog_snake_write_two_digits(1u, 42u, score);
    (void)frog_vga_text_write_string(1u, 48u, "SPEED ");
    frog_snake_write_two_digits(1u, 54u, speed_level);
}

static void frog_snake_draw_frame(void)
{
    uint8_t x;
    uint8_t y;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    (void)frog_vga_text_write_string(1u, 24u, "FROG SNAKE");
    (void)frog_vga_text_write_string(
        27u, 18u, "WASD: MOVE   P: PAUSE   R: RESTART   Q: QUIT"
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
    if (frog_uart_rx_ready()) {
        *character = (char)frog_uart_getc();
        return true;
    }
    return frog_console_input_poll_ps2(
        &frog_snake_input, character, 1u
    ) == 1u;
}

static char frog_snake_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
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

static void frog_snake_delay(uint32_t tick_delay)
{
    volatile uint32_t delay;

    for (delay = 0u; delay < tick_delay; ++delay) {
        __asm__ volatile ("" ::: "memory");
    }
}

static uint32_t frog_snake_faster_delay(uint32_t tick_delay)
{
    if (tick_delay <= FROG_SNAKE_MIN_TICK_DELAY + FROG_SNAKE_TICK_SPEEDUP) {
        return FROG_SNAKE_MIN_TICK_DELAY;
    }
    return tick_delay - FROG_SNAKE_TICK_SPEEDUP;
}

static bool frog_snake_wait_for_restart(void)
{
    char value;

    for (;;) {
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

static bool frog_snake_run(void)
{
    frog_snake_point_t snake[FROG_SNAKE_MAX_LENGTH];
    frog_snake_point_t apple;
    frog_snake_direction_t direction = FROG_SNAKE_RIGHT_DIRECTION;
    size_t length = 4u;
    size_t apple_index = 0u;
    size_t speed_level = 1u;
    uint32_t tick_delay = FROG_SNAKE_INITIAL_TICK_DELAY;
    bool paused = false;

    snake[0] = (frog_snake_point_t){12u, 10u};
    snake[1] = (frog_snake_point_t){11u, 10u};
    snake[2] = (frog_snake_point_t){10u, 10u};
    snake[3] = (frog_snake_point_t){9u, 10u};
    frog_snake_draw_frame();
    for (size_t index = 0u; index < length; ++index) {
        frog_snake_write_at(
            snake[index].x, snake[index].y,
            index == 0u ? (uint8_t)'O' : (uint8_t)'o'
        );
    }
    apple = frog_snake_next_apple(snake, length, &apple_index);
    frog_snake_write_at(apple.x, apple.y, (uint8_t)'@');
    frog_snake_write_status(length - 4u, speed_level);
    frog_ledr_write(1u);

    for (;;) {
        char value;
        frog_snake_point_t next = snake[0];
        frog_snake_point_t old_tail = snake[length - 1u];
        bool grow;
        size_t index;

        while (frog_snake_read_character(&value)) {
            value = frog_snake_lower(value);
            if (value == 'w' && direction != FROG_SNAKE_DOWN) {
                direction = FROG_SNAKE_UP;
            } else if (value == 's' && direction != FROG_SNAKE_UP) {
                direction = FROG_SNAKE_DOWN;
            } else if (value == 'a' &&
                       direction != FROG_SNAKE_RIGHT_DIRECTION) {
                direction = FROG_SNAKE_LEFT_DIRECTION;
            } else if (value == 'd' &&
                       direction != FROG_SNAKE_LEFT_DIRECTION) {
                direction = FROG_SNAKE_RIGHT_DIRECTION;
            } else if (value == 'p') {
                paused = !paused;
            } else if (value == 'r') {
                return true;
            } else if (value == 'q') {
                return false;
            }
        }
        if (paused) {
            frog_snake_delay(tick_delay);
            continue;
        }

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
                14u, 28u, "GAME OVER - R TO RESTART"
            );
            frog_ledr_write(0x3ffu);
            return frog_snake_wait_for_restart();
        }

        if (grow) {
            ++length;
            ++speed_level;
            tick_delay = frog_snake_faster_delay(tick_delay);
        }
        for (index = length - 1u; index != 0u; --index) {
            snake[index] = snake[index - 1u];
        }
        snake[0] = next;
        frog_snake_write_at(snake[1].x, snake[1].y, (uint8_t)'o');
        frog_snake_write_at(snake[0].x, snake[0].y, (uint8_t)'O');
        if (!grow) {
            frog_snake_write_at(old_tail.x, old_tail.y, (uint8_t)' ');
        } else {
            apple = frog_snake_next_apple(snake, length, &apple_index);
            frog_snake_write_at(apple.x, apple.y, (uint8_t)'@');
            frog_snake_write_status(length - 4u, speed_level);
            frog_ledr_write((uint32_t)length & 0x3ffu);
        }
        ++frog_snake_ticks;
        frog_snake_delay(tick_delay);
    }
}

int main(void)
{
    frog_console_input_init(&frog_snake_input);
    frog_uart_clear_rx();
    frog_uart_clear_errors();
    frog_snake_ticks = 0u;
    frog_demo_signature = FROG_SNAKE_READY;
    while (frog_snake_run()) {
    }
    frog_vga_text_clear();
    (void)frog_vga_text_write_string(14u, 27u, "FROG SNAKE STOPPED - R TO PLAY");
    for (;;) {
        if (frog_snake_wait_for_restart()) {
            while (frog_snake_run()) {
            }
        }
    }
}
