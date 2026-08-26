#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/mmio.h>
#include <frog/uart.h>
#include <frog/vga_text.h>

#define FROG_ARCADE_READY 0x41524344u
#define FROG_ARCADE_GUI_COMMAND_FLAG 0x80u
#define FROG_ARCADE_MENU 0u
#define FROG_ARCADE_MATH 1u
#define FROG_ARCADE_SNAKE 2u
#define FROG_ARCADE_RUNNER 3u
#define FROG_ARCADE_TIC_TAC_TOE 4u
#define FROG_ARCADE_GAME_COUNT 4u
#define FROG_ARCADE_LOOP_DELAY 0x00001000u

#define FROG_SNAKE_LEFT 18u
#define FROG_SNAKE_TOP 4u
#define FROG_SNAKE_WIDTH 44u
#define FROG_SNAKE_HEIGHT 21u
#define FROG_SNAKE_MAX_LENGTH 96u
#define FROG_SNAKE_TICK_LOOPS 44u

#define FROG_RUNNER_PLAYER_COLUMN 12u
#define FROG_RUNNER_GROUND_ROW 23u
#define FROG_RUNNER_TICK_LOOPS 30u

typedef struct {
    uint8_t x;
    uint8_t y;
} frog_arcade_point_t;

typedef enum {
    FROG_SNAKE_UP,
    FROG_SNAKE_DOWN,
    FROG_SNAKE_LEFT_DIRECTION,
    FROG_SNAKE_RIGHT_DIRECTION
} frog_arcade_direction_t;

typedef struct {
    frog_arcade_point_t body[FROG_SNAKE_MAX_LENGTH];
    frog_arcade_point_t apple;
    frog_arcade_direction_t direction;
    size_t length;
    size_t apple_index;
    uint32_t tick;
    bool paused;
    bool game_over;
} frog_arcade_snake_t;

typedef struct {
    uint8_t player_row;
    uint8_t obstacle_column;
    size_t jump_index;
    uint32_t score;
    uint32_t gap_cycle;
    uint32_t tick;
    bool paused;
    bool game_over;
} frog_arcade_runner_t;

typedef struct {
    char board[9];
    bool game_over;
} frog_arcade_tic_t;

typedef struct {
    size_t question;
    char input[6];
    size_t input_length;
    uint32_t score;
} frog_arcade_math_t;

typedef struct {
    bool has_character;
    char character;
    uint32_t selected_game;
} frog_arcade_input_event_t;

static const frog_arcade_point_t frog_snake_apples[] = {
    {8u, 5u}, {31u, 14u}, {20u, 8u}, {36u, 4u},
    {5u, 16u}, {27u, 2u}, {14u, 12u}, {39u, 17u},
};

static const uint8_t frog_runner_jump_rows[] = {
    21u, 19u, 17u, 16u, 16u, 17u, 19u, 21u, 22u,
};

static const uint8_t frog_tic_rows[9] = {
    9u, 9u, 9u, 13u, 13u, 13u, 17u, 17u, 17u,
};
static const uint8_t frog_tic_columns[9] = {
    31u, 39u, 47u, 31u, 39u, 47u, 31u, 39u, 47u,
};
static const uint8_t frog_tic_lines[8][3] = {
    {0u, 1u, 2u}, {3u, 4u, 5u}, {6u, 7u, 8u},
    {0u, 3u, 6u}, {1u, 4u, 7u}, {2u, 5u, 8u},
    {0u, 4u, 8u}, {2u, 4u, 6u},
};
static const uint8_t frog_tic_cpu_order[9] = {
    4u, 0u, 2u, 6u, 8u, 1u, 3u, 5u, 7u,
};

static const char *const frog_math_questions[] = {
    "WHAT IS 2 + 2?",
    "WHAT IS 7 * 8?",
    "WHAT IS 100 - 37?",
    "WHAT IS 12 * 12?",
};
static const char *const frog_math_answers[] = {
    "4", "56", "63", "144",
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_arcade_active_game;
volatile uint32_t frog_arcade_gui_ack;

static frog_console_input_t frog_arcade_input;
static frog_arcade_snake_t frog_snake;
static frog_arcade_runner_t frog_runner;
static frog_arcade_tic_t frog_tic;
static frog_arcade_math_t frog_math;

static char frog_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static void frog_delay(void)
{
    volatile uint32_t delay;

    for (delay = 0u; delay < FROG_ARCADE_LOOP_DELAY; ++delay) {
        __asm__ volatile ("" ::: "memory");
    }
}

static void frog_write_decimal(size_t row, size_t column, uint32_t value)
{
    char digits[6];
    uint32_t place = 10000u;
    size_t index;
    bool started = false;

    if (value > 99999u) {
        value = 99999u;
    }
    for (index = 0u; index < 5u; ++index) {
        uint8_t digit = 0u;

        while (value >= place) {
            value -= place;
            ++digit;
        }
        if (digit != 0u || started || place == 1u) {
            digits[index] = (char)('0' + digit);
            started = true;
        } else {
            digits[index] = ' ';
        }
        place = place == 10000u ? 1000u :
                place == 1000u ? 100u :
                place == 100u ? 10u : 1u;
    }
    digits[5] = '\0';
    (void)frog_vga_text_write_string(row, column, digits);
}

static void frog_arcade_show_menu(void)
{
    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    (void)frog_vga_text_write_string(2u, 27u, "FROG FPGA ARCADE");
    (void)frog_vga_text_write_string(4u, 18u, "ONE FPGA IMAGE - INSTANT GAME SWITCHING");
    (void)frog_vga_text_write_string(8u, 25u, "1  MATH CHALLENGE");
    (void)frog_vga_text_write_string(11u, 25u, "2  FROG SNAKE");
    (void)frog_vga_text_write_string(14u, 25u, "3  FROG RUNNER");
    (void)frog_vga_text_write_string(17u, 25u, "4  TIC-TAC-TOE");
    (void)frog_vga_text_write_string(22u, 16u, "SELECT IN THE GUI OR PRESS 1-4 ON PS/2 / UART");
    (void)frog_vga_text_write_string(25u, 21u, "GUI PLAY DOES NOT REQUIRE SW9=1");
    frog_ledr_write(1u);
    frog_arcade_active_game = FROG_ARCADE_MENU;
}

static frog_arcade_input_event_t frog_arcade_poll_input(void)
{
    frog_arcade_input_event_t event = {false, '\0', FROG_ARCADE_MENU};
    uint8_t encoded = (uint8_t)frog_hex_read(5u);

    if ((encoded & FROG_ARCADE_GUI_COMMAND_FLAG) != 0u) {
        uint8_t command = encoded & 0x7fu;

        frog_hex_write(5u, 0u);
        frog_arcade_gui_ack = command;
        if (command >= FROG_ARCADE_MATH &&
            command <= FROG_ARCADE_GAME_COUNT) {
            event.selected_game = command;
        } else {
            event.has_character = true;
            event.character = (char)command;
        }
        return event;
    }
    if (frog_uart_active() && frog_uart_rx_ready()) {
        event.has_character = true;
        event.character = (char)frog_uart_getc();
        return event;
    }
    event.has_character = frog_console_input_poll_ps2(
        &frog_arcade_input, &event.character, 1u
    ) == 1u;
    return event;
}

static void frog_snake_write_at(uint8_t x, uint8_t y, uint8_t value)
{
    (void)frog_vga_text_write(
        FROG_SNAKE_TOP + (size_t)y,
        FROG_SNAKE_LEFT + (size_t)x,
        value
    );
}

static bool frog_snake_point_used(
    const frog_arcade_point_t *body,
    size_t length,
    frog_arcade_point_t point
)
{
    size_t index;

    for (index = 0u; index < length; ++index) {
        if (body[index].x == point.x && body[index].y == point.y) {
            return true;
        }
    }
    return false;
}

static frog_arcade_point_t frog_snake_next_apple(void)
{
    size_t attempts;
    size_t count = sizeof(frog_snake_apples) / sizeof(frog_snake_apples[0]);

    for (attempts = 0u; attempts < count; ++attempts) {
        frog_arcade_point_t point = frog_snake_apples[frog_snake.apple_index];

        ++frog_snake.apple_index;
        if (frog_snake.apple_index == count) {
            frog_snake.apple_index = 0u;
        }
        if (!frog_snake_point_used(frog_snake.body, frog_snake.length, point)) {
            return point;
        }
    }
    return (frog_arcade_point_t){2u, 2u};
}

static void frog_snake_init(void)
{
    size_t index;
    uint8_t x;
    uint8_t y;

    frog_snake.length = 4u;
    frog_snake.apple_index = 0u;
    frog_snake.direction = FROG_SNAKE_RIGHT_DIRECTION;
    frog_snake.tick = 0u;
    frog_snake.paused = false;
    frog_snake.game_over = false;
    frog_snake.body[0] = (frog_arcade_point_t){12u, 10u};
    frog_snake.body[1] = (frog_arcade_point_t){11u, 10u};
    frog_snake.body[2] = (frog_arcade_point_t){10u, 10u};
    frog_snake.body[3] = (frog_arcade_point_t){9u, 10u};

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0au, 0x00u);
    (void)frog_vga_text_write_string(1u, 24u, "FROG SNAKE   SCORE     0");
    (void)frog_vga_text_write_string(
        27u, 13u, "WASD: MOVE   P: PAUSE   R: RESTART   Q: ARCADE"
    );
    for (x = 0u; x < FROG_SNAKE_WIDTH; ++x) {
        frog_snake_write_at(x, 0u, (uint8_t)'#');
        frog_snake_write_at(x, FROG_SNAKE_HEIGHT - 1u, (uint8_t)'#');
    }
    for (y = 1u; y + 1u < FROG_SNAKE_HEIGHT; ++y) {
        frog_snake_write_at(0u, y, (uint8_t)'#');
        frog_snake_write_at(FROG_SNAKE_WIDTH - 1u, y, (uint8_t)'#');
    }
    for (index = 0u; index < frog_snake.length; ++index) {
        frog_snake_write_at(
            frog_snake.body[index].x,
            frog_snake.body[index].y,
            index == 0u ? (uint8_t)'O' : (uint8_t)'o'
        );
    }
    frog_snake.apple = frog_snake_next_apple();
    frog_snake_write_at(frog_snake.apple.x, frog_snake.apple.y, (uint8_t)'@');
    frog_ledr_write(1u << FROG_ARCADE_SNAKE);
    frog_arcade_active_game = FROG_ARCADE_SNAKE;
}

static void frog_snake_input(char value)
{
    value = frog_lower(value);
    if (value == 'r') {
        frog_snake_init();
    } else if (value == 'p' && !frog_snake.game_over) {
        frog_snake.paused = !frog_snake.paused;
        frog_ledr_write(
            (1u << FROG_ARCADE_SNAKE) | (frog_snake.paused ? 0x200u : 0u)
        );
    } else if (!frog_snake.game_over) {
        if (value == 'w' && frog_snake.direction != FROG_SNAKE_DOWN) {
            frog_snake.direction = FROG_SNAKE_UP;
        } else if (value == 's' && frog_snake.direction != FROG_SNAKE_UP) {
            frog_snake.direction = FROG_SNAKE_DOWN;
        } else if (value == 'a' &&
                   frog_snake.direction != FROG_SNAKE_RIGHT_DIRECTION) {
            frog_snake.direction = FROG_SNAKE_LEFT_DIRECTION;
        } else if (value == 'd' &&
                   frog_snake.direction != FROG_SNAKE_LEFT_DIRECTION) {
            frog_snake.direction = FROG_SNAKE_RIGHT_DIRECTION;
        }
    }
}

static void frog_snake_tick(void)
{
    frog_arcade_point_t next;
    frog_arcade_point_t old_tail;
    bool grow;
    size_t index;

    if (frog_snake.paused || frog_snake.game_over) {
        return;
    }
    ++frog_snake.tick;
    if (frog_snake.tick < FROG_SNAKE_TICK_LOOPS) {
        return;
    }
    frog_snake.tick = 0u;
    next = frog_snake.body[0];
    old_tail = frog_snake.body[frog_snake.length - 1u];
    if (frog_snake.direction == FROG_SNAKE_UP) {
        --next.y;
    } else if (frog_snake.direction == FROG_SNAKE_DOWN) {
        ++next.y;
    } else if (frog_snake.direction == FROG_SNAKE_LEFT_DIRECTION) {
        --next.x;
    } else {
        ++next.x;
    }
    grow = next.x == frog_snake.apple.x && next.y == frog_snake.apple.y &&
           frog_snake.length < FROG_SNAKE_MAX_LENGTH;
    if (next.x == 0u || next.x + 1u == FROG_SNAKE_WIDTH ||
        next.y == 0u || next.y + 1u == FROG_SNAKE_HEIGHT ||
        frog_snake_point_used(
            frog_snake.body,
            grow ? frog_snake.length : frog_snake.length - 1u,
            next
        )) {
        frog_snake.game_over = true;
        (void)frog_vga_text_write_string(
            14u, 25u, "GAME OVER - R TO RESTART"
        );
        frog_ledr_write(0x3ffu);
        return;
    }
    if (grow) {
        ++frog_snake.length;
    }
    for (index = frog_snake.length - 1u; index != 0u; --index) {
        frog_snake.body[index] = frog_snake.body[index - 1u];
    }
    frog_snake.body[0] = next;
    frog_snake_write_at(frog_snake.body[1].x, frog_snake.body[1].y, (uint8_t)'o');
    frog_snake_write_at(frog_snake.body[0].x, frog_snake.body[0].y, (uint8_t)'O');
    if (!grow) {
        frog_snake_write_at(old_tail.x, old_tail.y, (uint8_t)' ');
    } else {
        frog_snake.apple = frog_snake_next_apple();
        frog_snake_write_at(frog_snake.apple.x, frog_snake.apple.y, (uint8_t)'@');
        frog_write_decimal(1u, 43u, (uint32_t)(frog_snake.length - 4u));
        frog_ledr_write((uint32_t)frog_snake.length & 0x3ffu);
    }
}

static void frog_runner_draw_obstacle(uint8_t column, uint8_t value)
{
    (void)frog_vga_text_write(21u, column, value);
    (void)frog_vga_text_write(22u, column, value);
}

static void frog_runner_init(void)
{
    size_t column;

    frog_runner.player_row = 22u;
    frog_runner.obstacle_column = 70u;
    frog_runner.jump_index = sizeof(frog_runner_jump_rows);
    frog_runner.score = 0u;
    frog_runner.gap_cycle = 0u;
    frog_runner.tick = 0u;
    frog_runner.paused = false;
    frog_runner.game_over = false;
    frog_vga_text_clear();
    frog_vga_text_color_write(0x0eu, 0x01u);
    (void)frog_vga_text_write_string(2u, 27u, "FROG RUNNER");
    (void)frog_vga_text_write_string(2u, 57u, "SCORE     0");
    (void)frog_vga_text_write_string(6u, 9u, "o        o");
    (void)frog_vga_text_write_string(10u, 52u, "o       o");
    (void)frog_vga_text_write_string(
        27u, 12u, "SPACE / W: JUMP   P: PAUSE   R: RESTART   Q: ARCADE"
    );
    for (column = 4u; column < 76u; ++column) {
        (void)frog_vga_text_write(FROG_RUNNER_GROUND_ROW, column, (uint8_t)'-');
    }
    (void)frog_vga_text_write(
        frog_runner.player_row, FROG_RUNNER_PLAYER_COLUMN, (uint8_t)'F'
    );
    frog_runner_draw_obstacle(frog_runner.obstacle_column, (uint8_t)'#');
    frog_ledr_write(1u << FROG_ARCADE_RUNNER);
    frog_arcade_active_game = FROG_ARCADE_RUNNER;
}

static void frog_runner_input(char value)
{
    value = frog_lower(value);
    if (value == 'r') {
        frog_runner_init();
    } else if (value == 'p' && !frog_runner.game_over) {
        frog_runner.paused = !frog_runner.paused;
        frog_ledr_write(
            (1u << FROG_ARCADE_RUNNER) | (frog_runner.paused ? 0x200u : 0u)
        );
    } else if ((value == ' ' || value == 'w') &&
               !frog_runner.game_over &&
               frog_runner.jump_index == sizeof(frog_runner_jump_rows)) {
        frog_runner.jump_index = 0u;
    }
}

static void frog_runner_tick(void)
{
    uint8_t old_player_row;
    uint8_t old_obstacle_column;

    if (frog_runner.paused || frog_runner.game_over) {
        return;
    }
    ++frog_runner.tick;
    if (frog_runner.tick < FROG_RUNNER_TICK_LOOPS) {
        return;
    }
    frog_runner.tick = 0u;
    old_player_row = frog_runner.player_row;
    old_obstacle_column = frog_runner.obstacle_column;
    if (frog_runner.jump_index < sizeof(frog_runner_jump_rows)) {
        frog_runner.player_row = frog_runner_jump_rows[frog_runner.jump_index];
        ++frog_runner.jump_index;
    } else {
        frog_runner.player_row = 22u;
    }
    if (frog_runner.obstacle_column > 4u) {
        --frog_runner.obstacle_column;
    } else {
        frog_runner.obstacle_column = (uint8_t)(68u + (frog_runner.gap_cycle & 7u));
        ++frog_runner.gap_cycle;
        ++frog_runner.score;
        frog_write_decimal(2u, 63u, frog_runner.score);
        frog_ledr_write((frog_runner.score & 0x1ffu) | (1u << FROG_ARCADE_RUNNER));
    }
    (void)frog_vga_text_write(
        old_player_row, FROG_RUNNER_PLAYER_COLUMN, (uint8_t)' '
    );
    frog_runner_draw_obstacle(old_obstacle_column, (uint8_t)' ');
    (void)frog_vga_text_write(
        frog_runner.player_row, FROG_RUNNER_PLAYER_COLUMN, (uint8_t)'F'
    );
    frog_runner_draw_obstacle(frog_runner.obstacle_column, (uint8_t)'#');
    if (frog_runner.obstacle_column == FROG_RUNNER_PLAYER_COLUMN &&
        frog_runner.player_row >= 21u) {
        frog_runner.game_over = true;
        (void)frog_vga_text_write_string(
            14u, 24u, "CRASH!  R TO RESTART"
        );
        frog_ledr_write(0x3ffu);
    }
}

static void frog_tic_draw(void)
{
    size_t index;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x01u);
    (void)frog_vga_text_write_string(2u, 29u, "FROG TIC-TAC-TOE");
    (void)frog_vga_text_write_string(5u, 25u, "YOU ARE X - CPU IS O");
    (void)frog_vga_text_write_string(11u, 28u, "-------+-------+-------");
    (void)frog_vga_text_write_string(15u, 28u, "-------+-------+-------");
    for (index = 8u; index <= 18u; ++index) {
        if (index != 11u && index != 15u) {
            (void)frog_vga_text_write_string(index, 28u, "       |       |       ");
        }
    }
    (void)frog_vga_text_write_string(
        24u, 19u, "PRESS 1-9 TO MOVE   R: RESTART   Q: ARCADE"
    );
    for (index = 0u; index < 9u; ++index) {
        uint8_t value = frog_tic.board[index] == ' ' ?
            (uint8_t)('1' + index) : (uint8_t)frog_tic.board[index];
        (void)frog_vga_text_write(
            frog_tic_rows[index], frog_tic_columns[index], value
        );
    }
}

static char frog_tic_winner(void)
{
    size_t index;

    for (index = 0u; index < 8u; ++index) {
        uint8_t a = frog_tic_lines[index][0];
        uint8_t b = frog_tic_lines[index][1];
        uint8_t c = frog_tic_lines[index][2];

        if (frog_tic.board[a] != ' ' &&
            frog_tic.board[a] == frog_tic.board[b] &&
            frog_tic.board[b] == frog_tic.board[c]) {
            return frog_tic.board[a];
        }
    }
    return ' ';
}

static bool frog_tic_full(void)
{
    size_t index;

    for (index = 0u; index < 9u; ++index) {
        if (frog_tic.board[index] == ' ') {
            return false;
        }
    }
    return true;
}

static void frog_tic_init(void)
{
    size_t index;

    for (index = 0u; index < 9u; ++index) {
        frog_tic.board[index] = ' ';
    }
    frog_tic.game_over = false;
    frog_tic_draw();
    frog_ledr_write(1u << FROG_ARCADE_TIC_TAC_TOE);
    frog_arcade_active_game = FROG_ARCADE_TIC_TAC_TOE;
}

static void frog_tic_show_result(const char *message, uint32_t leds)
{
    (void)frog_vga_text_write_string(21u, 27u, "                          ");
    (void)frog_vga_text_write_string(21u, 27u, message);
    frog_ledr_write(leds);
    frog_tic.game_over = true;
}

static void frog_tic_input(char value)
{
    size_t index;

    value = frog_lower(value);
    if (value == 'r') {
        frog_tic_init();
        return;
    }
    if (frog_tic.game_over || value < '1' || value > '9') {
        return;
    }
    index = (size_t)(value - '1');
    if (frog_tic.board[index] != ' ') {
        return;
    }
    frog_tic.board[index] = 'X';
    frog_tic_draw();
    if (frog_tic_winner() == 'X') {
        frog_tic_show_result("YOU WIN!  R TO RESTART", 0x155u);
        return;
    }
    if (frog_tic_full()) {
        frog_tic_show_result("DRAW GAME  R TO RESTART", 0x0aau);
        return;
    }
    for (index = 0u; index < 9u; ++index) {
        uint8_t cell = frog_tic_cpu_order[index];

        if (frog_tic.board[cell] == ' ') {
            frog_tic.board[cell] = 'O';
            break;
        }
    }
    frog_tic_draw();
    if (frog_tic_winner() == 'O') {
        frog_tic_show_result("CPU WINS  R TO RESTART", 0x200u);
    } else if (frog_tic_full()) {
        frog_tic_show_result("DRAW GAME  R TO RESTART", 0x0aau);
    }
}

static bool frog_text_equal(const char *left, const char *right)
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

static void frog_math_draw(void)
{
    frog_vga_text_clear();
    frog_vga_text_color_write(0x0bu, 0x00u);
    (void)frog_vga_text_write_string(2u, 27u, "FROG MATH CHALLENGE");
    (void)frog_vga_text_write_string(7u, 30u, frog_math_questions[frog_math.question]);
    (void)frog_vga_text_write_string(11u, 28u, "ANSWER: ______");
    (void)frog_vga_text_write_string(15u, 30u, "SCORE:");
    frog_write_decimal(15u, 37u, frog_math.score);
    (void)frog_vga_text_write_string(
        24u, 18u, "TYPE DIGITS + ENTER   R: RESTART   Q: ARCADE"
    );
}

static void frog_math_init(void)
{
    frog_math.question = 0u;
    frog_math.input_length = 0u;
    frog_math.input[0] = '\0';
    frog_math.score = 0u;
    frog_math_draw();
    frog_ledr_write(1u << FROG_ARCADE_MATH);
    frog_arcade_active_game = FROG_ARCADE_MATH;
}

static void frog_math_input(char value)
{
    value = frog_lower(value);
    if (value == 'r') {
        frog_math_init();
        return;
    }
    if (value >= '0' && value <= '9' &&
        frog_math.input_length + 1u < sizeof(frog_math.input)) {
        frog_math.input[frog_math.input_length++] = value;
        frog_math.input[frog_math.input_length] = '\0';
        (void)frog_vga_text_write_string(11u, 36u, "      ");
        (void)frog_vga_text_write_string(11u, 36u, frog_math.input);
        return;
    }
    if ((value == '\b' || value == 0x7fu) && frog_math.input_length != 0u) {
        --frog_math.input_length;
        frog_math.input[frog_math.input_length] = '\0';
        (void)frog_vga_text_write_string(11u, 36u, "      ");
        (void)frog_vga_text_write_string(11u, 36u, frog_math.input);
        return;
    }
    if (value == '\r' || value == '\n') {
        bool correct = frog_text_equal(
            frog_math.input, frog_math_answers[frog_math.question]
        );

        (void)frog_vga_text_write_string(19u, 24u, "                                ");
        if (correct) {
            (void)frog_vga_text_write_string(19u, 29u, "CORRECT! LED PARTY!");
            ++frog_math.score;
            frog_ledr_write(0x3ffu);
            ++frog_math.question;
            if (frog_math.question ==
                sizeof(frog_math_questions) / sizeof(frog_math_questions[0])) {
                frog_math.question = 0u;
            }
        } else {
            (void)frog_vga_text_write_string(19u, 31u, "TRY AGAIN");
            frog_ledr_write(1u << FROG_ARCADE_MATH);
        }
        frog_math.input_length = 0u;
        frog_math.input[0] = '\0';
        if (correct) {
            frog_math_draw();
        } else {
            (void)frog_vga_text_write_string(11u, 36u, "      ");
        }
    }
}

static void frog_arcade_select(uint32_t game)
{
    if (game == FROG_ARCADE_MATH) {
        frog_math_init();
    } else if (game == FROG_ARCADE_SNAKE) {
        frog_snake_init();
    } else if (game == FROG_ARCADE_RUNNER) {
        frog_runner_init();
    } else if (game == FROG_ARCADE_TIC_TAC_TOE) {
        frog_tic_init();
    } else {
        frog_arcade_show_menu();
    }
}

static void frog_arcade_handle_character(char value)
{
    value = frog_lower(value);
    if (value == 'q') {
        frog_arcade_show_menu();
        return;
    }
    if (frog_arcade_active_game == FROG_ARCADE_MENU) {
        if (value >= '1' && value <= '4') {
            frog_arcade_select((uint32_t)(value - '0'));
        }
    } else if (frog_arcade_active_game == FROG_ARCADE_MATH) {
        frog_math_input(value);
    } else if (frog_arcade_active_game == FROG_ARCADE_SNAKE) {
        frog_snake_input(value);
    } else if (frog_arcade_active_game == FROG_ARCADE_RUNNER) {
        frog_runner_input(value);
    } else if (frog_arcade_active_game == FROG_ARCADE_TIC_TAC_TOE) {
        frog_tic_input(value);
    }
}

int main(void)
{
    frog_console_input_init(&frog_arcade_input);
    frog_uart_clear_rx();
    frog_uart_clear_errors();
    frog_arcade_gui_ack = 0u;
    frog_demo_signature = FROG_ARCADE_READY;
    frog_arcade_show_menu();

    for (;;) {
        frog_arcade_input_event_t event = frog_arcade_poll_input();

        if (event.selected_game != FROG_ARCADE_MENU) {
            frog_arcade_select(event.selected_game);
        } else if (event.has_character) {
            frog_arcade_handle_character(event.character);
        }
        if (frog_arcade_active_game == FROG_ARCADE_SNAKE) {
            frog_snake_tick();
        } else if (frog_arcade_active_game == FROG_ARCADE_RUNNER) {
            frog_runner_tick();
        }
        frog_delay();
    }
}
