#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/csr.h>
#include <frog/directional_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/stdio.h>
#include <frog/vga_text.h>

#define FROG_TIC_TAC_TOE_READY 0x54494354u
#define FROG_TIC_NAME_CAPACITY 16u
#define FROG_TIC_MAX_ROUNDS    9u
/* 100 ms of continuous neutral at the DE10-Lite's 25 MHz CPU clock. */
#define FROG_TIC_CENTER_CYCLES 2500000u
#ifndef FROG_TIC_READ_CYCLES
#define FROG_TIC_READ_CYCLES() frog_csr_read(0xb00)
#endif

static const uint8_t frog_tic_lines[8][3] = {
    {0u, 1u, 2u}, {3u, 4u, 5u}, {6u, 7u, 8u},
    {0u, 3u, 6u}, {1u, 4u, 7u}, {2u, 5u, 8u},
    {0u, 4u, 8u}, {2u, 4u, 6u},
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_tic_round;
volatile uint32_t frog_tic_x_score;
volatile uint32_t frog_tic_o_score;
volatile uint32_t frog_tic_draws;

static frog_keyboard_input_t frog_tic_input;
static char frog_tic_x_name[FROG_TIC_NAME_CAPACITY];
static char frog_tic_o_name[FROG_TIC_NAME_CAPACITY];
static frog_directional_input_t frog_tic_joystick;
static size_t frog_tic_selected;
static bool frog_tic_stick_ready;
static bool frog_tic_center_tracking;
static uint32_t frog_tic_center_since;

static void frog_tic_clear_line(size_t row)
{
    size_t column;

    for (column = 0u; column < FROG_VGA_TEXT_COLS; ++column) {
        (void)frog_vga_text_write(row, column, (uint8_t)' ');
    }
}

static void frog_tic_write_u32(size_t row, size_t column, uint32_t value)
{
    // Names, rounds, wins, and draws are all bounded by the 1-9 match size.
    uint8_t digit = value <= FROG_TIC_MAX_ROUNDS ?
        (uint8_t)value : FROG_TIC_MAX_ROUNDS;
    (void)frog_vga_text_write(row, column, (uint8_t)('0' + digit));
}

static const char *frog_tic_player_name(uint32_t player)
{
    return player == 0u ? frog_tic_x_name : frog_tic_o_name;
}

static char frog_tic_player_mark(uint32_t player)
{
    return player == 0u ? 'X' : 'O';
}

static void frog_tic_draw_status(uint32_t round_count, uint32_t player)
{
    frog_tic_clear_line(2u);
    (void)frog_vga_text_write_string(2u, 2u, "ROUND ");
    frog_tic_write_u32(2u, 8u, frog_tic_round);
    (void)frog_vga_text_write_string(2u, 10u, " OF ");
    frog_tic_write_u32(2u, 14u, round_count);

    frog_tic_clear_line(3u);
    (void)frog_vga_text_write_string(3u, 2u, frog_tic_x_name);
    (void)frog_vga_text_write_string(3u, 19u, "(X): ");
    frog_tic_write_u32(3u, 24u, frog_tic_x_score);
    (void)frog_vga_text_write_string(3u, 31u, frog_tic_o_name);
    (void)frog_vga_text_write_string(3u, 48u, "(O): ");
    frog_tic_write_u32(3u, 53u, frog_tic_o_score);
    (void)frog_vga_text_write_string(3u, 60u, "DRAWS: ");
    frog_tic_write_u32(3u, 67u, frog_tic_draws);

    frog_tic_clear_line(5u);
    (void)frog_vga_text_write_string(5u, 2u, "TURN: ");
    (void)frog_vga_text_write_string(5u, 8u, frog_tic_player_name(player));
    (void)frog_vga_text_write(5u, 25u, (uint8_t)'(');
    (void)frog_vga_text_write(5u, 26u, (uint8_t)frog_tic_player_mark(player));
    (void)frog_vga_text_write(5u, 27u, (uint8_t)')');
}

static void frog_tic_draw_cell(size_t index, char value)
{
    static const uint8_t rows[9] = {
        7u, 7u, 7u, 11u, 11u, 11u, 15u, 15u, 15u,
    };
    static const uint8_t columns[9] = {
        24u, 30u, 36u, 24u, 30u, 36u, 24u, 30u, 36u,
    };
    size_t row = rows[index];
    size_t column = columns[index];

    for (size_t offset = 0u; offset < 3u; ++offset) {
        (void)frog_vga_text_write_string(row + offset, column, "     ");
    }
    (void)frog_vga_text_write(row + 1u, column + 2u,
        value == ' ' ? (uint8_t)('1' + index) : (uint8_t)value);
    if (index == frog_tic_selected) {
        (void)frog_vga_text_write(row + 1u, column + 1u, (uint8_t)'[');
        (void)frog_vga_text_write(row + 1u, column + 3u, (uint8_t)']');
    }
}

static void frog_tic_draw_board(
    const char board[9],
    uint32_t round_count,
    uint32_t player
)
{
    size_t index;
    size_t row;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0eu, 0x00u);
    (void)frog_vga_text_write_string(
        0u, 25u, "~ FROG TIC-TAC-TOE: LILY LEAGUE ~"
    );
    frog_tic_draw_status(round_count, player);
    for (row = 7u; row <= 17u; ++row) {
        if (row == 10u || row == 14u) {
            (void)frog_vga_text_write_string(
                row, 24u, "-----+-----+-----"
            );
        } else {
            (void)frog_vga_text_write(row, 29u, (uint8_t)'|');
            (void)frog_vga_text_write(row, 35u, (uint8_t)'|');
        }
    }
    (void)frog_vga_text_write_string(
        20u, 15u, "1-9: CHOOSE CELL  STICK: MOVE  CLICK: SELECT"
    );
    (void)frog_vga_text_write_string(
        27u, 18u, "TWO PLAYERS - KEYBOARD / STICK - BEST FROG WINS"
    );

    for (index = 0u; index < 9u; ++index) {
        frog_tic_draw_cell(index, board[index]);
    }
}

static char frog_tic_winner(const char board[9])
{
    size_t index;

    for (index = 0u; index < 8u; ++index) {
        uint8_t a = frog_tic_lines[index][0];
        uint8_t b = frog_tic_lines[index][1];
        uint8_t c = frog_tic_lines[index][2];
        if (board[a] != ' ' && board[a] == board[b] && board[b] == board[c]) {
            return board[a];
        }
    }
    return ' ';
}

static bool frog_tic_full(const char board[9])
{
    size_t index;

    for (index = 0u; index < 9u; ++index) {
        if (board[index] == ' ') {
            return false;
        }
    }
    return true;
}

static bool frog_tic_read_character(char *character)
{
    frog_keyboard_event_t event;
    frog_keyboard_poll_result_t result =
        frog_keyboard_input_poll(&frog_tic_input, &event);

    return result == FROG_KEYBOARD_POLL_EVENT &&
           frog_console_input_feed_event(&event, character);
}

/* One step per excursion. Brief neutral crossings must not rearm the cursor. */
static void frog_tic_move_cursor(frog_input_direction_t direction)
{
    size_t column = frog_tic_selected;
    if (direction == FROG_INPUT_CENTER) {
        uint32_t now = FROG_TIC_READ_CYCLES();
        if (!frog_tic_center_tracking) {
            frog_tic_center_since = now;
            frog_tic_center_tracking = true;
        }
        if ((uint32_t)(now - frog_tic_center_since) >= FROG_TIC_CENTER_CYCLES) {
            frog_tic_stick_ready = true;
        }
        return;
    }
    frog_tic_center_tracking = false;
    if (!frog_tic_stick_ready) return;
    frog_tic_stick_ready = false;
    while (column >= 3u) column -= 3u;
    if (direction == FROG_INPUT_LEFT && column != 0u) --frog_tic_selected;
    if (direction == FROG_INPUT_RIGHT && column != 2u) ++frog_tic_selected;
    if (direction == FROG_INPUT_UP && frog_tic_selected >= 3u) frog_tic_selected -= 3u;
    if (direction == FROG_INPUT_DOWN && frog_tic_selected < 6u) frog_tic_selected += 3u;
}

/* Digits have priority over a simultaneous click; occupied cells never win. */
static size_t frog_tic_choose_cell(const char board[9], char key, bool clicked)
{
    size_t cell = key >= '1' && key <= '9' ? (size_t)(key - '1') :
                  clicked ? frog_tic_selected : 9u;
    return cell < 9u && board[cell] == ' ' ? cell : 9u;
}

static size_t frog_tic_wait_for_move(const char board[9])
{
    for (;;) {
        char value = 0;
        size_t previous = frog_tic_selected;
        bool clicked;
        size_t cell;

        (void)frog_tic_read_character(&value);
        frog_tic_move_cursor(frog_joystick_direction());
        if (previous != frog_tic_selected) {
            frog_tic_draw_cell(previous, board[previous]);
            frog_tic_draw_cell(frog_tic_selected, board[frog_tic_selected]);
        }
        clicked = frog_directional_input_take_press(&frog_tic_joystick);
        cell = frog_tic_choose_cell(board, value, clicked);
        if (cell < 9u) {
            frog_tic_selected = cell;
            return cell;
        }
        if (clicked || (value >= '1' && value <= '9')) {
            frog_tic_clear_line(20u);
            (void)frog_vga_text_write_string(
                20u, 29u, "CELL IS NOT AVAILABLE"
            );
        }
    }
}

static void frog_tic_wait_for_enter(void)
{
    for (;;) {
        char value;

        if (frog_tic_read_character(&value) &&
            (value == '\r' || value == '\n')) {
            return;
        }
    }
}

static void frog_tic_show_round_result(char winner)
{
    frog_tic_clear_line(20u);
    if (winner == 'X' || winner == 'O') {
        uint32_t player = winner == 'X' ? 0u : 1u;
        (void)frog_vga_text_write_string(20u, 24u, "ROUND WINNER: ");
        (void)frog_vga_text_write_string(
            20u, 38u, frog_tic_player_name(player)
        );
        (void)frog_vga_text_write(20u, 55u, (uint8_t)'(');
        (void)frog_vga_text_write(20u, 56u, (uint8_t)winner);
        (void)frog_vga_text_write(20u, 57u, (uint8_t)')');
    } else {
        (void)frog_vga_text_write_string(20u, 34u, "ROUND DRAW");
    }
    (void)frog_vga_text_write_string(22u, 25u, "PRESS ENTER FOR NEXT ROUND");
}

static void frog_tic_show_match_result(uint32_t round_count)
{
    frog_vga_text_clear();
    (void)frog_vga_text_write_string(3u, 27u, "FROG MATCH COMPLETE");
    (void)frog_vga_text_write_string(7u, 20u, frog_tic_x_name);
    (void)frog_vga_text_write_string(7u, 37u, "(X) SCORE: ");
    frog_tic_write_u32(7u, 48u, frog_tic_x_score);
    (void)frog_vga_text_write_string(9u, 20u, frog_tic_o_name);
    (void)frog_vga_text_write_string(9u, 37u, "(O) SCORE: ");
    frog_tic_write_u32(9u, 48u, frog_tic_o_score);
    (void)frog_vga_text_write_string(11u, 20u, "DRAWS: ");
    frog_tic_write_u32(11u, 27u, frog_tic_draws);
    (void)frog_vga_text_write_string(11u, 37u, "ROUNDS: ");
    frog_tic_write_u32(11u, 45u, round_count);

    if (frog_tic_x_score > frog_tic_o_score) {
        (void)frog_vga_text_write_string(15u, 24u, "MATCH WINNER: ");
        (void)frog_vga_text_write_string(15u, 38u, frog_tic_x_name);
        frog_ledr_write(0x155u);
    } else if (frog_tic_o_score > frog_tic_x_score) {
        (void)frog_vga_text_write_string(15u, 24u, "MATCH WINNER: ");
        (void)frog_vga_text_write_string(15u, 38u, frog_tic_o_name);
        frog_ledr_write(0x2aau);
    } else {
        (void)frog_vga_text_write_string(15u, 32u, "MATCH DRAW");
        frog_ledr_write(0x0aau);
    }
    (void)frog_vga_text_write_string(
        19u, 22u, "GAME OVER - PRESS ENTER FOR MENU"
    );
}

static void frog_tic_show_landing(void)
{
    frog_vga_text_clear();
    frog_vga_text_color_write(0x0eu, 0x00u);
    (void)frog_vga_text_write_string(
        5u, 24u, "~ FROG TIC-TAC-TOE ~"
    );
    (void)frog_vga_text_write_string(
        10u, 27u, "LILY LEAGUE READY"
    );
    (void)frog_vga_text_write_string(
        13u, 27u, "PRESS ENTER TO START"
    );
    (void)frog_vga_text_write_string(
        17u, 20u, "TWO PLAYERS - NAMES - 1 TO 9 ROUNDS"
    );
}

static uint32_t frog_tic_setup(void)
{
    frog_scan_string_t x_name = {
        frog_tic_x_name, sizeof(frog_tic_x_name)
    };
    frog_scan_string_t o_name = {
        frog_tic_o_name, sizeof(frog_tic_o_name)
    };
    uint32_t rounds = 0u;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x01u);
    frog_printf("FROG TIC-TAC-TOE\n\n");
    frog_printf("Player X name: ");
    while (frog_scanf("%15s", &x_name) != 1) {
        frog_printf("Try Player X name again: ");
    }
    frog_printf("Player O name: ");
    while (frog_scanf("%15s", &o_name) != 1) {
        frog_printf("Try Player O name again: ");
    }
    while (rounds == 0u || rounds > FROG_TIC_MAX_ROUNDS) {
        frog_printf("Rounds (1-9): ");
        if (frog_scanf("%u", &rounds) != 1) {
            rounds = 0u;
        }
    }
    return rounds;
}

static void frog_tic_play_match(void)
{
    uint32_t round_count = frog_tic_setup();

    frog_tic_round = 0u;
    frog_tic_x_score = 0u;
    frog_tic_o_score = 0u;
    frog_tic_draws = 0u;

    for (frog_tic_round = 1u;
         frog_tic_round <= round_count;
         ++frog_tic_round) {
        char board[9] = {' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '};
        uint32_t player = (frog_tic_round - 1u) & 1u;
        char winner = ' ';

        frog_tic_selected = 4u;
        frog_tic_stick_ready = false;
        frog_tic_center_tracking = false;
        frog_directional_input_init(&frog_tic_joystick);
        frog_tic_draw_board(board, round_count, player);
        while (winner == ' ' && !frog_tic_full(board)) {
            size_t cell = frog_tic_wait_for_move(board);
            board[cell] = frog_tic_player_mark(player);
            winner = frog_tic_winner(board);
            if (winner == ' ' && !frog_tic_full(board)) {
                player ^= 1u;
            }
            frog_tic_draw_board(board, round_count, player);
        }

        if (winner == 'X') {
            ++frog_tic_x_score;
        } else if (winner == 'O') {
            ++frog_tic_o_score;
        } else {
            ++frog_tic_draws;
        }
        frog_tic_draw_status(round_count, player);
        frog_tic_show_round_result(winner);
        if (frog_tic_round != round_count) {
            frog_tic_wait_for_enter();
        }
    }

    frog_tic_show_match_result(round_count);
}

int main(void)
{
    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&frog_tic_input);
    frog_keyboard_input_clear(&frog_tic_input);
    frog_demo_signature = FROG_TIC_TAC_TOE_READY;

    for (;;) {
        frog_tic_show_landing();
        frog_tic_wait_for_enter();
        frog_tic_play_match();
        frog_tic_wait_for_enter();
    }
}
