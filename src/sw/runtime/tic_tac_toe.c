#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/mmio.h>
#include <frog/uart.h>
#include <frog/vga_text.h>

#define FROG_TIC_TAC_TOE_READY 0x54494354u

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

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_tic_games;

static frog_console_input_t frog_tic_input;

static bool frog_tic_read_character(char *character)
{
    if (frog_uart_active() && frog_uart_rx_ready()) {
        *character = (char)frog_uart_getc();
        return true;
    }
    return frog_console_input_poll_ps2(&frog_tic_input, character, 1u) == 1u;
}

static char frog_tic_lower(char value)
{
    if (value >= 'A' && value <= 'Z') {
        return (char)(value - 'A' + 'a');
    }
    return value;
}

static void frog_tic_draw_board(const char board[9])
{
    size_t index;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x01u);
    (void)frog_vga_text_write_string(2u, 29u, "FROG TIC-TAC-TOE");
    (void)frog_vga_text_write_string(5u, 25u, "YOU ARE X - CPU IS O");
    (void)frog_vga_text_write_string(11u, 28u, "-------+-------+-------");
    (void)frog_vga_text_write_string(15u, 28u, "-------+-------+-------");
    (void)frog_vga_text_write_string(8u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(9u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(10u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(12u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(13u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(14u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(16u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(17u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(18u, 28u, "       |       |       ");
    (void)frog_vga_text_write_string(
        24u, 22u, "PRESS 1-9 TO MOVE   R: RESTART   Q: QUIT"
    );
    for (index = 0u; index < 9u; ++index) {
        uint8_t value = board[index] == ' ' ?
            (uint8_t)('1' + index) : (uint8_t)board[index];
        (void)frog_vga_text_write(
            frog_tic_rows[index], frog_tic_columns[index], value
        );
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

static void frog_tic_cpu_move(char board[9])
{
    size_t index;

    for (index = 0u; index < 9u; ++index) {
        uint8_t cell = frog_tic_cpu_order[index];
        if (board[cell] == ' ') {
            board[cell] = 'O';
            return;
        }
    }
}

static void frog_tic_show_result(const char *message, uint32_t leds)
{
    (void)frog_vga_text_write_string(21u, 27u, "                          ");
    (void)frog_vga_text_write_string(21u, 27u, message);
    frog_ledr_write(leds);
    (void)frog_uart_puts_if_active(message);
    (void)frog_uart_puts_if_active(
        " Press R for another game or Q to stop.\r\n"
    );
}

static bool frog_tic_wait_after_result(void)
{
    for (;;) {
        char value;

        if (!frog_tic_read_character(&value)) {
            continue;
        }
        value = frog_tic_lower(value);
        if (value == 'r') {
            return true;
        }
        if (value == 'q') {
            return false;
        }
    }
}

static bool frog_tic_run_game(void)
{
    char board[9] = {' ', ' ', ' ', ' ', ' ', ' ', ' ', ' ', ' '};

    frog_tic_draw_board(board);
    frog_ledr_write(1u);
    (void)frog_uart_puts_if_active(
        "\r\nTic-Tac-Toe: choose a square 1-9. You are X.\r\n"
    );
    for (;;) {
        char value;

        if (!frog_tic_read_character(&value)) {
            continue;
        }
        value = frog_tic_lower(value);
        if (value == 'q') {
            return false;
        }
        if (value == 'r') {
            return true;
        }
        if (value < '1' || value > '9') {
            continue;
        }
        {
            size_t cell = (size_t)(value - '1');
            if (board[cell] != ' ') {
                (void)frog_uart_puts_if_active(
                    "That square is already occupied.\r\n"
                );
                continue;
            }
            board[cell] = 'X';
        }
        frog_tic_draw_board(board);
        if (frog_tic_winner(board) == 'X') {
            frog_tic_show_result("YOU WIN!", 0x155u);
            return frog_tic_wait_after_result();
        }
        if (frog_tic_full(board)) {
            frog_tic_show_result("DRAW GAME", 0x0aau);
            return frog_tic_wait_after_result();
        }
        frog_tic_cpu_move(board);
        frog_tic_draw_board(board);
        if (frog_tic_winner(board) == 'O') {
            frog_tic_show_result("CPU WINS", 0x200u);
            return frog_tic_wait_after_result();
        }
        if (frog_tic_full(board)) {
            frog_tic_show_result("DRAW GAME", 0x0aau);
            return frog_tic_wait_after_result();
        }
    }
}

int main(void)
{
    frog_console_input_init(&frog_tic_input);
    frog_uart_clear_rx();
    frog_uart_clear_errors();
    frog_tic_games = 0u;
    frog_demo_signature = FROG_TIC_TAC_TOE_READY;
    for (;;) {
        ++frog_tic_games;
        while (!frog_tic_run_game()) {
            frog_vga_text_clear();
            (void)frog_vga_text_write_string(
                14u, 27u, "TIC-TAC-TOE STOPPED - R TO PLAY"
            );
            for (;;) {
                char value;
                if (frog_tic_read_character(&value) &&
                    frog_tic_lower(value) == 'r') {
                    break;
                }
            }
        }
    }
}
