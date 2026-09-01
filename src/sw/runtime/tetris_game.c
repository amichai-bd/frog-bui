#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>

#define FROG_TETRIS_READY 0x54455452u
#define FROG_TETRIS_WIDTH 10
#define FROG_TETRIS_HEIGHT 18
#define FROG_TETRIS_LEFT 8u
#define FROG_TETRIS_TOP 4u
#define FROG_TETRIS_BASE_GRAVITY_TICKS 40u
#define FROG_TETRIS_GRAVITY_STEP_TICKS 8u
#define FROG_TETRIS_MIN_GRAVITY_TICKS 8u
#define FROG_TETRIS_BASE_DROP_MS 450u
#define FROG_TETRIS_DROP_STEP_MS 100u
#define FROG_TETRIS_MIN_DROP_MS 150u
#define FROG_TETRIS_LINES_PER_LEVEL 2u
#define FROG_TETRIS_MAX_LEVEL 6u
#define FROG_TETRIS_GHOST_GLYPH 0xb0u
#define FROG_TETRIS_ACTIVE_GLYPH 0xb2u
#define FROG_TETRIS_LOCKED_GLYPH 0xdbu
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
} frog_tetris_piece_t;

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

static bool frog_tetris_read_character(char *character)
{
    frog_keyboard_event_t event;
    frog_keyboard_poll_result_t result =
        frog_keyboard_input_poll(&frog_tetris_input, &event);

    return result == FROG_KEYBOARD_POLL_EVENT &&
           frog_console_input_feed_event(&event, character);
}

static char frog_tetris_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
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
    (void)frog_vga_text_write_string(1u, 31u, "FROG TETRIS");
    (void)frog_vga_text_write_string(
        2u, 8u, "SCORE 000000  LINES 000  LEVEL 01  DROP 450MS"
    );
    (void)frog_vga_text_write_string(3u, 8u, "+----------+");
    (void)frog_vga_text_write_string(
        FROG_TETRIS_TOP + FROG_TETRIS_HEIGHT,
        FROG_TETRIS_LEFT,
        "+----------+"
    );
    for (row = 0u; row < (size_t)FROG_TETRIS_HEIGHT; ++row) {
        (void)frog_vga_text_write(FROG_TETRIS_TOP + row, 8u, (uint8_t)'|');
        (void)frog_vga_text_write(FROG_TETRIS_TOP + row, 19u, (uint8_t)'|');
    }
    (void)frog_vga_text_write_string(5u, 28u, "NEXT:");
    (void)frog_vga_text_write_string(6u, 28u, "PIECES: 000");
    (void)frog_vga_text_write_string(7u, 28u, "STATE: RUNNING");
    (void)frog_vga_text_write_string(10u, 28u, "A / D  MOVE");
    (void)frog_vga_text_write_string(11u, 28u, "W      ROTATE");
    (void)frog_vga_text_write_string(12u, 28u, "S      SOFT DROP");
    (void)frog_vga_text_write_string(13u, 28u, "SPACE  HARD DROP");
    (void)frog_vga_text_write_string(14u, 28u, "P      PAUSE");
    (void)frog_vga_text_write_string(15u, 28u, "R      RESTART");
    (void)frog_vga_text_write_string(16u, 28u, "Q      QUIT");
    (void)frog_vga_text_write_string(18u, 28u, "GHOST  LANDING GUIDE");
    (void)frog_vga_text_write_string(
        25u, 8u, "AI OBSERVES ALL 80x30 VGA CELLS THROUGH LIVE UART"
    );
    (void)frog_vga_text_write_string(
        27u, 8u, "DETERMINISTIC PRACTICE BAG - OPEN WITH FIVE O PIECES"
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

static void frog_tetris_draw(
    const frog_tetris_piece_t *piece,
    uint8_t next_type,
    const char *state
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
            uint8_t value = (uint8_t)'.';

            if (frog_tetris_board[row][column] != 0u) {
                value = FROG_TETRIS_LOCKED_GLYPH;
            }
            if (show_ghost && frog_tetris_active_cell(&ghost, row, column)) {
                value = FROG_TETRIS_GHOST_GLYPH;
            }
            if (piece != NULL && frog_tetris_active_cell(piece, row, column)) {
                value = FROG_TETRIS_ACTIVE_GLYPH;
            }
            (void)frog_vga_text_write(
                FROG_TETRIS_TOP + (size_t)row,
                FROG_TETRIS_LEFT + 1u + (size_t)column,
                value
            );
        }
    }
    frog_tetris_write_number(2u, 14u, frog_tetris_score, 6u);
    frog_tetris_write_number(2u, 28u, frog_tetris_lines, 3u);
    frog_tetris_write_number(2u, 39u, frog_tetris_level, 2u);
    frog_tetris_write_number(2u, 48u, frog_tetris_drop_ms, 3u);
    frog_tetris_write_number(6u, 36u, frog_tetris_pieces, 3u);
    (void)frog_vga_text_write(5u, 34u, (uint8_t)frog_tetris_names[next_type]);
    (void)frog_vga_text_write_string(7u, 35u, "          ");
    (void)frog_vga_text_write_string(7u, 35u, state);
}

static void frog_tetris_lock(const frog_tetris_piece_t *piece)
{
    uint16_t mask = frog_tetris_masks[piece->type][piece->rotation];
    int row;
    int column;

    for (row = 0; row < 4; ++row) {
        for (column = 0; column < 4; ++column) {
            if (frog_tetris_mask_cell(mask, row, column)) {
                int x = (int)piece->x + column;
                int y = (int)piece->y + row;

                frog_tetris_board[y][x] = 1u;
            }
        }
    }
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

    while (row >= 0) {
        bool full = true;
        int column;

        for (column = 0; column < FROG_TETRIS_WIDTH; ++column) {
            if (frog_tetris_board[row][column] == 0u) {
                full = false;
                break;
            }
        }
        if (!full) {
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
        ++cleared;
    }
    frog_tetris_lines += cleared;
    if (cleared == 1u) {
        frog_tetris_score += 100u;
    } else if (cleared == 2u) {
        frog_tetris_score += 300u;
    } else if (cleared == 3u) {
        frog_tetris_score += 500u;
    } else if (cleared >= 4u) {
        frog_tetris_score += 800u;
    }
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
        char value;

        if (frog_tetris_read_character(&value)) {
            value = frog_tetris_lower(value);
            if (value == 'r') {
                return true;
            }
            if (value == 'q') {
                return false;
            }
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

    frog_tetris_reset_board();
    frog_tetris_draw_frame();
    piece = frog_tetris_spawn(frog_tetris_sequence_at(sequence_index));
    ++sequence_index;
    next_type = frog_tetris_sequence_at(sequence_index);
    frog_tetris_draw(&piece, next_type, "RUNNING");

    for (;;) {
        char value;
        bool changed = false;
        bool lock_now = false;

        while (frog_tetris_read_character(&value)) {
            value = frog_tetris_lower(value);
            if (value == 'a' && !paused) {
                changed = frog_tetris_move(&piece, -1, 0) || changed;
            } else if (value == 'd' && !paused) {
                changed = frog_tetris_move(&piece, 1, 0) || changed;
            } else if (value == 'w' && !paused) {
                changed = frog_tetris_rotate(&piece) || changed;
            } else if (value == 's' && !paused) {
                if (frog_tetris_move(&piece, 0, 1)) {
                    ++frog_tetris_score;
                    changed = true;
                } else {
                    lock_now = true;
                }
            } else if (value == ' ' && !paused) {
                while (frog_tetris_move(&piece, 0, 1)) {
                    frog_tetris_score += 2u;
                }
                changed = true;
                lock_now = true;
            } else if (value == 'p') {
                paused = !paused;
                changed = true;
            } else if (value == 'r') {
                return true;
            } else if (value == 'q') {
                return false;
            }
        }

        if (!paused && !lock_now) {
            ++gravity_ticks;
            if (gravity_ticks >= frog_tetris_gravity_ticks()) {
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
            if (!frog_tetris_fits(&piece)) {
                frog_tetris_draw(NULL, next_type, "GAME OVER");
                (void)frog_vga_text_write_string(
                    20u, 28u, "GAME OVER - R RESTART"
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
                paused ? "PAUSED" : "RUNNING"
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
    frog_demo_signature = FROG_TETRIS_READY;
    while (frog_tetris_run()) {
    }
    frog_vga_text_clear();
    (void)frog_vga_text_write_string(14u, 25u, "FROG TETRIS STOPPED - R TO PLAY");
    for (;;) {
        if (frog_tetris_wait_for_restart()) {
            while (frog_tetris_run()) {
            }
        }
    }
}
