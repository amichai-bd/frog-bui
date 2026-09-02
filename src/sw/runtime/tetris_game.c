#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_font.h>
#include <frog/vga_text.h>

#define FROG_TETRIS_READY 0x54455452u
#define FROG_TETRIS_WIDTH 10
#define FROG_TETRIS_HEIGHT 18
#define FROG_TETRIS_LEFT 8u
#define FROG_TETRIS_TOP 4u
#define FROG_TETRIS_CELL_WIDTH 2u
#define FROG_TETRIS_BOARD_TEXT_WIDTH \
    (FROG_TETRIS_WIDTH * FROG_TETRIS_CELL_WIDTH)
#define FROG_TETRIS_RIGHT \
    (FROG_TETRIS_LEFT + 1u + FROG_TETRIS_BOARD_TEXT_WIDTH)
#define FROG_TETRIS_BASE_GRAVITY_TICKS 40u
#define FROG_TETRIS_GRAVITY_STEP_TICKS 8u
#define FROG_TETRIS_MIN_GRAVITY_TICKS 8u
#define FROG_TETRIS_SOFT_DROP_DIVISOR 4u
#define FROG_TETRIS_MIN_SOFT_DROP_TICKS 2u
#define FROG_TETRIS_BASE_DROP_MS 450u
#define FROG_TETRIS_DROP_STEP_MS 100u
#define FROG_TETRIS_MIN_DROP_MS 150u
#define FROG_TETRIS_LINES_PER_LEVEL 2u
#define FROG_TETRIS_MAX_LEVEL 6u
#define FROG_TETRIS_ACTIVE_LEFT_GLYPH 1u
#define FROG_TETRIS_ACTIVE_RIGHT_GLYPH 2u
#define FROG_TETRIS_LOCKED_LEFT_GLYPH 3u
#define FROG_TETRIS_LOCKED_RIGHT_GLYPH 4u
#define FROG_TETRIS_GHOST_LEFT_GLYPH 5u
#define FROG_TETRIS_GHOST_RIGHT_GLYPH 6u
#define FROG_TETRIS_CLEAR_LEFT_GLYPH 7u
#define FROG_TETRIS_CLEAR_RIGHT_GLYPH 8u
#ifndef FROG_TETRIS_LOOP_DELAY
#define FROG_TETRIS_LOOP_DELAY 0x00010000u
#endif

enum {
    FROG_TETRIS_I,
    FROG_TETRIS_O,
    FROG_TETRIS_T,
    FROG_TETRIS_S,
    FROG_TETRIS_Z,
    FROG_TETRIS_J,
    FROG_TETRIS_L,
    FROG_TETRIS_PIECE_COUNT
};

typedef struct {
    uint8_t type;
    uint8_t rotation;
    int8_t x;
    int8_t y;
    bool scored;
} frog_tetris_piece_t;

typedef enum {
    FROG_TETRIS_ACTION_NONE,
    FROG_TETRIS_ACTION_START,
    FROG_TETRIS_ACTION_LEFT,
    FROG_TETRIS_ACTION_RIGHT,
    FROG_TETRIS_ACTION_ROTATE,
    FROG_TETRIS_ACTION_SOFT_DROP_PRESS,
    FROG_TETRIS_ACTION_SOFT_DROP_RELEASE,
    FROG_TETRIS_ACTION_HARD_DROP_PRESS,
    FROG_TETRIS_ACTION_HARD_DROP_RELEASE,
    FROG_TETRIS_ACTION_PAUSE,
    FROG_TETRIS_ACTION_RESTART,
    FROG_TETRIS_ACTION_QUIT,
} frog_tetris_action_t;

typedef enum {
    FROG_TETRIS_STATE_READY,
    FROG_TETRIS_STATE_RUNNING,
    FROG_TETRIS_STATE_PAUSED,
    FROG_TETRIS_STATE_GAME_OVER,
} frog_tetris_state_t;

static const uint16_t frog_tetris_masks[FROG_TETRIS_PIECE_COUNT][4] = {
    {0x00f0u, 0x4444u, 0x0f00u, 0x2222u},
    {0x0066u, 0x0066u, 0x0066u, 0x0066u},
    {0x0072u, 0x0262u, 0x0270u, 0x0232u},
    {0x0036u, 0x0462u, 0x0036u, 0x0462u},
    {0x0063u, 0x0264u, 0x0063u, 0x0264u},
    {0x0071u, 0x0226u, 0x0470u, 0x0322u},
    {0x0074u, 0x0622u, 0x0170u, 0x0223u},
};

/* Five opening O pieces make a deterministic two-line teaching setup. */
static const uint8_t frog_tetris_sequence[] = {
    FROG_TETRIS_O, FROG_TETRIS_O, FROG_TETRIS_O,
    FROG_TETRIS_O, FROG_TETRIS_O,
    FROG_TETRIS_I, FROG_TETRIS_T, FROG_TETRIS_S,
    FROG_TETRIS_Z, FROG_TETRIS_J, FROG_TETRIS_L,
};

static const char frog_tetris_names[] = "IOTSZJL";

/* Two 8x16 glyphs form one visibly bounded 16x16 logical block. */
static const uint8_t frog_tetris_active_left[FROG_VGA_GLYPH_HEIGHT] = {
    0xffu, 0xffu, 0x55u, 0xaau, 0x55u, 0xaau, 0x55u, 0xaau,
    0x55u, 0xaau, 0x55u, 0xaau, 0x55u, 0xaau, 0xffu, 0xffu,
};
static const uint8_t frog_tetris_active_right[FROG_VGA_GLYPH_HEIGHT] = {
    0xffu, 0xffu, 0xaau, 0x55u, 0xaau, 0x55u, 0xaau, 0x55u,
    0xaau, 0x55u, 0xaau, 0x55u, 0xaau, 0x55u, 0xffu, 0xffu,
};
static const uint8_t frog_tetris_locked_left[FROG_VGA_GLYPH_HEIGHT] = {
    0xffu, 0x7fu, 0x7du, 0x7bu, 0x77u, 0x6fu, 0x5fu, 0x3fu,
    0x3fu, 0x5fu, 0x6fu, 0x77u, 0x7bu, 0x7du, 0x7fu, 0xffu,
};
static const uint8_t frog_tetris_locked_right[FROG_VGA_GLYPH_HEIGHT] = {
    0xffu, 0xfeu, 0xbeu, 0xdeu, 0xeeu, 0xf6u, 0xfau, 0xfcu,
    0xfcu, 0xfau, 0xf6u, 0xeeu, 0xdeu, 0xbeu, 0xfeu, 0xffu,
};
static const uint8_t frog_tetris_ghost_left[FROG_VGA_GLYPH_HEIGHT] = {
    0x55u, 0x00u, 0x01u, 0x00u, 0x01u, 0x00u, 0x01u, 0x00u,
    0x01u, 0x00u, 0x01u, 0x00u, 0x01u, 0x00u, 0x00u, 0x55u,
};
static const uint8_t frog_tetris_ghost_right[FROG_VGA_GLYPH_HEIGHT] = {
    0xaau, 0x00u, 0x80u, 0x00u, 0x80u, 0x00u, 0x80u, 0x00u,
    0x80u, 0x00u, 0x80u, 0x00u, 0x80u, 0x00u, 0x00u, 0xaau,
};
static const uint8_t frog_tetris_clear_left[FROG_VGA_GLYPH_HEIGHT] = {
    0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u,
    0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u,
};
static const uint8_t frog_tetris_clear_right[FROG_VGA_GLYPH_HEIGHT] = {
    0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu,
    0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu, 0x00u, 0xffu,
};
static uint8_t frog_tetris_board[FROG_TETRIS_HEIGHT][FROG_TETRIS_WIDTH];
static frog_keyboard_input_t frog_tetris_input;

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_tetris_score;
volatile uint32_t frog_tetris_lines;
volatile uint32_t frog_tetris_pieces;
volatile uint32_t frog_tetris_level;
volatile uint32_t frog_tetris_drop_ms;

static void frog_tetris_delay(void)
{
    volatile uint32_t delay;

    for (delay = 0u; delay < FROG_TETRIS_LOOP_DELAY; ++delay) {
        __asm__ volatile ("" ::: "memory");
    }
}

static void frog_tetris_line_flash_delay(void)
{
    volatile uint32_t delay;
    uint32_t limit = FROG_TETRIS_LOOP_DELAY * 4u;

    for (delay = 0u; delay < limit; ++delay) {
        __asm__ volatile ("" ::: "memory");
    }
}

static void frog_tetris_install_art(void)
{
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_ACTIVE_LEFT_GLYPH, frog_tetris_active_left
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_ACTIVE_RIGHT_GLYPH, frog_tetris_active_right
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_LOCKED_LEFT_GLYPH, frog_tetris_locked_left
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_LOCKED_RIGHT_GLYPH, frog_tetris_locked_right
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_GHOST_LEFT_GLYPH, frog_tetris_ghost_left
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_GHOST_RIGHT_GLYPH, frog_tetris_ghost_right
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_CLEAR_LEFT_GLYPH, frog_tetris_clear_left
    );
    (void)frog_vga_font_write_glyph(
        FROG_TETRIS_CLEAR_RIGHT_GLYPH, frog_tetris_clear_right
    );
}

static char frog_tetris_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static frog_tetris_action_t frog_tetris_poll_action(void)
{
    frog_keyboard_event_t event;
    char value;

    if (frog_keyboard_input_poll(&frog_tetris_input, &event) !=
        FROG_KEYBOARD_POLL_EVENT) {
        return FROG_TETRIS_ACTION_NONE;
    }
    if (event.key == FROG_KEY_SPACE) {
        return event.pressed ? FROG_TETRIS_ACTION_HARD_DROP_PRESS
                             : FROG_TETRIS_ACTION_HARD_DROP_RELEASE;
    }
    if (event.key == FROG_KEY_ENTER) {
        return event.pressed ? FROG_TETRIS_ACTION_START
                             : FROG_TETRIS_ACTION_NONE;
    }
    if (event.key == (frog_key_code_t)'s') {
        return event.pressed ? FROG_TETRIS_ACTION_SOFT_DROP_PRESS
                             : FROG_TETRIS_ACTION_SOFT_DROP_RELEASE;
    }
    if (!event.pressed ||
        !frog_console_input_feed_event(&event, &value)) {
        return FROG_TETRIS_ACTION_NONE;
    }
    value = frog_tetris_lower(value);
    if (value == 'a') {
        return FROG_TETRIS_ACTION_LEFT;
    }
    if (value == 'd') {
        return FROG_TETRIS_ACTION_RIGHT;
    }
    if (value == 'w') {
        return FROG_TETRIS_ACTION_ROTATE;
    }
    if (value == 'p') {
        return FROG_TETRIS_ACTION_PAUSE;
    }
    if (value == 'r') {
        return FROG_TETRIS_ACTION_RESTART;
    }
    if (value == 'q') {
        return FROG_TETRIS_ACTION_QUIT;
    }
    return FROG_TETRIS_ACTION_NONE;
}

static bool frog_tetris_mask_cell(uint16_t mask, int row, int column)
{
    unsigned bit = (unsigned)(row * 4 + column);

    return (mask & ((uint16_t)1u << bit)) != 0u;
}

static bool frog_tetris_fits(const frog_tetris_piece_t *piece)
{
    uint16_t mask = frog_tetris_masks[piece->type][piece->rotation];
    int row;
    int column;

    for (row = 0; row < 4; ++row) {
        for (column = 0; column < 4; ++column) {
            int x;
            int y;

            if (!frog_tetris_mask_cell(mask, row, column)) {
                continue;
            }
            x = (int)piece->x + column;
            y = (int)piece->y + row;
            if (x < 0 || x >= FROG_TETRIS_WIDTH ||
                y < 0 || y >= FROG_TETRIS_HEIGHT ||
                frog_tetris_board[y][x] != 0u) {
                return false;
            }
        }
    }
    return true;
}

static bool frog_tetris_move(frog_tetris_piece_t *piece, int dx, int dy)
{
    frog_tetris_piece_t candidate = *piece;

    candidate.x = (int8_t)((int)candidate.x + dx);
    candidate.y = (int8_t)((int)candidate.y + dy);
    if (!frog_tetris_fits(&candidate)) {
        return false;
    }
    *piece = candidate;
    return true;
}

static bool frog_tetris_soft_drop(frog_tetris_piece_t *piece)
{
    return frog_tetris_move(piece, 0, 1);
}

static void frog_tetris_hard_drop(frog_tetris_piece_t *piece)
{
    while (frog_tetris_move(piece, 0, 1)) {
    }
}

static bool frog_tetris_rotate(frog_tetris_piece_t *piece)
{
    static const int8_t kicks[] = {0, -1, 1, -2, 2};
    frog_tetris_piece_t candidate = *piece;
    size_t index;

    candidate.rotation = (uint8_t)((candidate.rotation + 1u) & 3u);
    for (index = 0u; index < sizeof(kicks); ++index) {
        candidate.x = (int8_t)((int)piece->x + kicks[index]);
        if (frog_tetris_fits(&candidate)) {
            *piece = candidate;
            return true;
        }
    }
    return false;
}

static void frog_tetris_write_number(
    size_t row,
    size_t column,
    uint32_t value,
    size_t width
)
{
    static const uint32_t places[] = {
        100000u, 10000u, 1000u, 100u, 10u, 1u,
    };
    char digits[7];
    size_t first = 6u - width;
    size_t index;

    if (value > 999999u) {
        value = 999999u;
    }
    for (index = first; index < 6u; ++index) {
        uint8_t digit = 0u;

        while (value >= places[index]) {
            value -= places[index];
            ++digit;
        }
        digits[index - first] = (char)('0' + digit);
    }
    digits[width] = '\0';
    (void)frog_vga_text_write_string(row, column, digits);
}

static void frog_tetris_draw_frame(void)
{
    size_t row;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x01u);
    (void)frog_vga_text_write_string(0u, 31u, "~ FROG TETRIS ~");
    (void)frog_vga_text_write_string(
        2u, 8u, "SCORE 000000  LINES 000  LEVEL 01  SPEED 450MS"
    );
    (void)frog_vga_text_write_string(3u, 8u, "+--------------------+");
    (void)frog_vga_text_write_string(
        FROG_TETRIS_TOP + FROG_TETRIS_HEIGHT,
        FROG_TETRIS_LEFT,
        "+--------------------+"
    );
    for (row = 0u; row < (size_t)FROG_TETRIS_HEIGHT; ++row) {
        (void)frog_vga_text_write(FROG_TETRIS_TOP + row, FROG_TETRIS_LEFT, (uint8_t)'|');
        (void)frog_vga_text_write(FROG_TETRIS_TOP + row, FROG_TETRIS_RIGHT, (uint8_t)'|');
    }
    (void)frog_vga_text_write_string(4u, 38u, "NEXT");
    (void)frog_vga_text_write_string(10u, 38u, "STATE");
    (void)frog_vga_text_write_string(13u, 38u, "CONTROLS");
    (void)frog_vga_text_write_string(14u, 38u, "A / D  MOVE");
    (void)frog_vga_text_write_string(15u, 38u, "W      ROTATE");
    (void)frog_vga_text_write_string(16u, 38u, "HOLD S SOFT DROP");
    (void)frog_vga_text_write_string(17u, 38u, "SPACE  HARD DROP");
    (void)frog_vga_text_write_string(18u, 38u, "P      PAUSE");
    (void)frog_vga_text_write_string(19u, 38u, "R      RESTART");
    (void)frog_vga_text_write_string(20u, 38u, "Q      QUIT");
    (void)frog_vga_text_write_string(23u, 38u, "BOTTOM NEED: 10");
    (void)frog_vga_text_write_string(
        25u, 19u, "GHOST OUTLINE = LANDING GUIDE"
    );
    (void)frog_vga_text_write_string(
        27u, 19u, "RETRO FPGA EDITION - PRESS ENTER TO START"
    );
}

static bool frog_tetris_active_cell(
    const frog_tetris_piece_t *piece,
    int board_row,
    int board_column
)
{
    int local_row = board_row - (int)piece->y;
    int local_column = board_column - (int)piece->x;

    return local_row >= 0 && local_row < 4 &&
           local_column >= 0 && local_column < 4 &&
           frog_tetris_mask_cell(
               frog_tetris_masks[piece->type][piece->rotation],
               local_row,
               local_column
           );
}

static void frog_tetris_write_cell(
    int board_row,
    int board_column,
    uint8_t left,
    uint8_t right
)
{
    size_t screen_column = FROG_TETRIS_LEFT + 1u +
        (size_t)board_column * FROG_TETRIS_CELL_WIDTH;

    (void)frog_vga_text_write(
        FROG_TETRIS_TOP + (size_t)board_row, screen_column, left
    );
    (void)frog_vga_text_write(
        FROG_TETRIS_TOP + (size_t)board_row, screen_column + 1u, right
    );
}

static const char *frog_tetris_state_name(frog_tetris_state_t state)
{
    if (state == FROG_TETRIS_STATE_READY) {
        return "READY";
    }
    if (state == FROG_TETRIS_STATE_PAUSED) {
        return "PAUSED";
    }
    if (state == FROG_TETRIS_STATE_GAME_OVER) {
        return "GAME OVER";
    }
    return "RUNNING";
}

static void frog_tetris_draw_next(uint8_t next_type)
{
    uint16_t mask = frog_tetris_masks[next_type][0];
    int row;
    int column;

    for (row = 0; row < 4; ++row) {
        (void)frog_vga_text_write_string(
            5u + (size_t)row, 38u, "        "
        );
        for (column = 0; column < 4; ++column) {
            if (frog_tetris_mask_cell(mask, row, column)) {
                size_t screen_column = 38u + (size_t)column * 2u;

                (void)frog_vga_text_write(
                    5u + (size_t)row,
                    screen_column,
                    FROG_TETRIS_ACTIVE_LEFT_GLYPH
                );
                (void)frog_vga_text_write(
                    5u + (size_t)row,
                    screen_column + 1u,
                    FROG_TETRIS_ACTIVE_RIGHT_GLYPH
                );
            }
        }
    }
    (void)frog_vga_text_write(4u, 43u, (uint8_t)':');
    (void)frog_vga_text_write(4u, 45u, (uint8_t)frog_tetris_names[next_type]);
}

static uint32_t frog_tetris_bottom_gap(void)
{
    int row;

    for (row = FROG_TETRIS_HEIGHT - 1; row >= 0; --row) {
        uint32_t filled = 0u;
        int column;

        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            if (frog_tetris_board[row][column] != 0u) {
                ++filled;
            }
        }
        if (filled != 0u) {
            return FROG_TETRIS_WIDTH - filled;
        }
    }
    return FROG_TETRIS_WIDTH;
}

static void frog_tetris_draw_overlay(frog_tetris_state_t state)
{
    if (state == FROG_TETRIS_STATE_READY) {
        (void)frog_vga_text_write_string(10u, 13u, "FROG TETRIS");
        (void)frog_vga_text_write_string(12u, 15u, "READY");
        (void)frog_vga_text_write_string(14u, 11u, "PRESS ENTER");
        (void)frog_vga_text_write_string(16u, 13u, "TO START");
    } else if (state == FROG_TETRIS_STATE_PAUSED) {
        (void)frog_vga_text_write_string(11u, 15u, "PAUSED");
        (void)frog_vga_text_write_string(13u, 10u, "PRESS P TO RESUME");
    } else if (state == FROG_TETRIS_STATE_GAME_OVER) {
        (void)frog_vga_text_write_string(11u, 13u, "GAME OVER");
        (void)frog_vga_text_write_string(13u, 10u, "PRESS R FOR MENU");
    }
}

static void frog_tetris_draw(
    const frog_tetris_piece_t *piece,
    uint8_t next_type,
    frog_tetris_state_t state
)
{
    int row;
    int column;
    frog_tetris_piece_t ghost;
    bool show_ghost = false;

    if (piece != NULL) {
        ghost = *piece;
        while (frog_tetris_move(&ghost, 0, 1)) {
        }
        show_ghost = ghost.y != piece->y;
    }

    for (row = 0; row < FROG_TETRIS_HEIGHT; ++row) {
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            uint8_t left = (uint8_t)'.';
            uint8_t right = (uint8_t)'.';

            if (frog_tetris_board[row][column] != 0u) {
                left = FROG_TETRIS_LOCKED_LEFT_GLYPH;
                right = FROG_TETRIS_LOCKED_RIGHT_GLYPH;
            }
            if (show_ghost && frog_tetris_active_cell(&ghost, row, column)) {
                left = FROG_TETRIS_GHOST_LEFT_GLYPH;
                right = FROG_TETRIS_GHOST_RIGHT_GLYPH;
            }
            if (piece != NULL && frog_tetris_active_cell(piece, row, column)) {
                left = FROG_TETRIS_ACTIVE_LEFT_GLYPH;
                right = FROG_TETRIS_ACTIVE_RIGHT_GLYPH;
            }
            frog_tetris_write_cell(row, column, left, right);
        }
    }
    frog_tetris_write_number(2u, 14u, frog_tetris_score, 6u);
    frog_tetris_write_number(2u, 28u, frog_tetris_lines, 3u);
    frog_tetris_write_number(2u, 39u, frog_tetris_level, 2u);
    frog_tetris_write_number(2u, 49u, frog_tetris_drop_ms, 3u);
    frog_tetris_write_number(23u, 51u, frog_tetris_bottom_gap(), 2u);
    frog_tetris_draw_next(next_type);
    (void)frog_vga_text_write_string(11u, 38u, "                  ");
    (void)frog_vga_text_write_string(
        11u, 38u, frog_tetris_state_name(state)
    );
    frog_tetris_draw_overlay(state);
}

static void frog_tetris_lock(frog_tetris_piece_t *piece)
{
    uint16_t mask = frog_tetris_masks[piece->type][piece->rotation];
    uint32_t occupied_cells = 0u;
    int row;
    int column;

    if (piece->scored) {
        return;
    }
    for (row = 0; row < 4; ++row) {
        for (column = 0; column < 4; ++column) {
            if (frog_tetris_mask_cell(mask, row, column)) {
                int x = (int)piece->x + column;
                int y = (int)piece->y + row;

                frog_tetris_board[y][x] = 1u;
                ++occupied_cells;
            }
        }
    }
    piece->scored = true;
    frog_tetris_score += occupied_cells;
    ++frog_tetris_pieces;
}

static uint32_t frog_tetris_gravity_ticks(void)
{
    uint32_t ticks = FROG_TETRIS_BASE_GRAVITY_TICKS;
    uint32_t level = 1u;

    while (level < frog_tetris_level &&
           ticks > FROG_TETRIS_MIN_GRAVITY_TICKS) {
        ticks -= FROG_TETRIS_GRAVITY_STEP_TICKS;
        ++level;
    }
    if (ticks < FROG_TETRIS_MIN_GRAVITY_TICKS) {
        ticks = FROG_TETRIS_MIN_GRAVITY_TICKS;
    }
    return ticks;
}

static uint32_t frog_tetris_soft_drop_ticks(void)
{
    uint32_t ticks = frog_tetris_gravity_ticks() /
                     FROG_TETRIS_SOFT_DROP_DIVISOR;

    return ticks < FROG_TETRIS_MIN_SOFT_DROP_TICKS
        ? FROG_TETRIS_MIN_SOFT_DROP_TICKS
        : ticks;
}

static bool frog_tetris_row_full(int row)
{
    int column;

    for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
        if (frog_tetris_board[row][column] == 0u) {
            return false;
        }
    }
    return true;
}

static void frog_tetris_update_level(void)
{
    uint32_t remaining = frog_tetris_lines;
    uint32_t level = 1u;
    uint32_t drop_ms = FROG_TETRIS_BASE_DROP_MS;

    while (remaining >= FROG_TETRIS_LINES_PER_LEVEL &&
           level < FROG_TETRIS_MAX_LEVEL) {
        remaining -= FROG_TETRIS_LINES_PER_LEVEL;
        ++level;
        if (drop_ms > FROG_TETRIS_MIN_DROP_MS) {
            drop_ms -= FROG_TETRIS_DROP_STEP_MS;
        }
    }
    if (drop_ms < FROG_TETRIS_MIN_DROP_MS) {
        drop_ms = FROG_TETRIS_MIN_DROP_MS;
    }
    frog_tetris_level = level;
    frog_tetris_drop_ms = drop_ms;
}

static uint32_t frog_tetris_clear_lines(void)
{
    uint32_t cleared = 0u;
    int row = FROG_TETRIS_HEIGHT - 1;

    for (int scan_row = 0; scan_row < FROG_TETRIS_HEIGHT; ++scan_row) {
        if (frog_tetris_row_full(scan_row)) {
            int column;

            ++cleared;
            for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
                frog_tetris_write_cell(
                    scan_row,
                    column,
                    FROG_TETRIS_CLEAR_LEFT_GLYPH,
                    FROG_TETRIS_CLEAR_RIGHT_GLYPH
                );
            }
        }
    }
    if (cleared != 0u) {
        frog_tetris_line_flash_delay();
    }

    while (row >= 0) {
        int column;

        if (!frog_tetris_row_full(row)) {
            --row;
            continue;
        }
        for (int destination = row; destination > 0; --destination) {
            for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
                frog_tetris_board[destination][column] =
                    frog_tetris_board[destination - 1][column];
            }
        }
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            frog_tetris_board[0][column] = 0u;
        }
    }
    frog_tetris_lines += cleared;
    frog_tetris_update_level();
    frog_ledr_write(frog_tetris_lines & 0x3ffu);
    return cleared;
}

static uint8_t frog_tetris_sequence_at(size_t index)
{
    while (index >= sizeof(frog_tetris_sequence)) {
        index -= sizeof(frog_tetris_sequence);
    }
    return frog_tetris_sequence[index];
}

static frog_tetris_piece_t frog_tetris_spawn(uint8_t type)
{
    frog_tetris_piece_t piece;

    piece.type = type;
    piece.rotation = 0u;
    piece.x = 3;
    piece.y = 0;
    piece.scored = false;
    return piece;
}

static void frog_tetris_reset_board(void)
{
    int row;
    int column;

    for (row = 0; row < FROG_TETRIS_HEIGHT; ++row) {
        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            frog_tetris_board[row][column] = 0u;
        }
    }
    frog_tetris_score = 0u;
    frog_tetris_lines = 0u;
    frog_tetris_pieces = 0u;
    frog_tetris_level = 1u;
    frog_tetris_drop_ms = FROG_TETRIS_BASE_DROP_MS;
    frog_ledr_write(0u);
}

static bool frog_tetris_wait_for_restart(void)
{
    for (;;) {
        frog_tetris_action_t action = frog_tetris_poll_action();

        if (action == FROG_TETRIS_ACTION_RESTART) {
            return true;
        }
        if (action == FROG_TETRIS_ACTION_QUIT) {
            return false;
        }
    }
}

static bool frog_tetris_wait_for_start(void)
{
    uint8_t first_type = frog_tetris_sequence_at(0u);

    frog_tetris_reset_board();
    frog_tetris_draw_frame();
    frog_tetris_draw(NULL, first_type, FROG_TETRIS_STATE_READY);
    for (;;) {
        frog_tetris_action_t action = frog_tetris_poll_action();

        if (action == FROG_TETRIS_ACTION_START) {
            return true;
        }
        if (action == FROG_TETRIS_ACTION_QUIT) {
            return false;
        }
    }
}

static bool frog_tetris_run(void)
{
    size_t sequence_index = 0u;
    frog_tetris_piece_t piece;
    uint8_t next_type;
    uint32_t gravity_ticks = 0u;
    bool paused = false;
    bool soft_drop = false;
    bool hard_drop_held = false;

    frog_tetris_reset_board();
    frog_tetris_draw_frame();
    piece = frog_tetris_spawn(frog_tetris_sequence_at(sequence_index));
    ++sequence_index;
    next_type = frog_tetris_sequence_at(sequence_index);
    frog_tetris_draw(&piece, next_type, FROG_TETRIS_STATE_RUNNING);

    for (;;) {
        frog_tetris_action_t action;
        bool changed = false;
        bool lock_now = false;

        while ((action = frog_tetris_poll_action()) !=
               FROG_TETRIS_ACTION_NONE) {
            if (action == FROG_TETRIS_ACTION_LEFT && !paused) {
                changed = frog_tetris_move(&piece, -1, 0) || changed;
            } else if (action == FROG_TETRIS_ACTION_RIGHT && !paused) {
                changed = frog_tetris_move(&piece, 1, 0) || changed;
            } else if (action == FROG_TETRIS_ACTION_ROTATE && !paused) {
                changed = frog_tetris_rotate(&piece) || changed;
            } else if (action == FROG_TETRIS_ACTION_SOFT_DROP_PRESS && !paused) {
                soft_drop = true;
                if (frog_tetris_soft_drop(&piece)) {
                    gravity_ticks = 0u;
                    changed = true;
                } else {
                    lock_now = true;
                }
            } else if (action == FROG_TETRIS_ACTION_SOFT_DROP_RELEASE) {
                soft_drop = false;
            } else if (action == FROG_TETRIS_ACTION_HARD_DROP_PRESS &&
                       !paused && !hard_drop_held) {
                hard_drop_held = true;
                frog_tetris_hard_drop(&piece);
                changed = true;
                lock_now = true;
                soft_drop = false;
            } else if (action == FROG_TETRIS_ACTION_HARD_DROP_RELEASE) {
                hard_drop_held = false;
            } else if (action == FROG_TETRIS_ACTION_PAUSE) {
                paused = !paused;
                soft_drop = false;
                changed = true;
            } else if (action == FROG_TETRIS_ACTION_RESTART) {
                return true;
            } else if (action == FROG_TETRIS_ACTION_QUIT) {
                return false;
            }
        }

        if (!paused && !lock_now) {
            ++gravity_ticks;
            uint32_t threshold = soft_drop
                ? frog_tetris_soft_drop_ticks()
                : frog_tetris_gravity_ticks();

            if (gravity_ticks >= threshold) {
                gravity_ticks = 0u;
                if (!frog_tetris_move(&piece, 0, 1)) {
                    lock_now = true;
                }
                changed = true;
            }
        }

        if (lock_now) {
            frog_tetris_lock(&piece);
            (void)frog_tetris_clear_lines();
            piece = frog_tetris_spawn(next_type);
            ++sequence_index;
            next_type = frog_tetris_sequence_at(sequence_index);
            gravity_ticks = 0u;
            soft_drop = false;
            if (!frog_tetris_fits(&piece)) {
                frog_tetris_draw(
                    NULL, next_type, FROG_TETRIS_STATE_GAME_OVER
                );
                frog_ledr_write(0x3ffu);
                return frog_tetris_wait_for_restart();
            }
            changed = true;
        }
        if (changed) {
            frog_tetris_draw(
                &piece,
                next_type,
                paused ? FROG_TETRIS_STATE_PAUSED :
                         FROG_TETRIS_STATE_RUNNING
            );
        }
        frog_tetris_delay();
    }
}

int main(void)
{
    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&frog_tetris_input);
    frog_keyboard_input_clear(&frog_tetris_input);
    frog_tetris_install_art();
    frog_demo_signature = FROG_TETRIS_READY;
    for (;;) {
        if (!frog_tetris_wait_for_start() || !frog_tetris_run()) {
            frog_vga_text_clear();
            (void)frog_vga_text_write_string(
                14u, 25u, "FROG TETRIS STOPPED - R TO PLAY"
            );
            while (!frog_tetris_wait_for_restart()) {
            }
        }
    }
}
