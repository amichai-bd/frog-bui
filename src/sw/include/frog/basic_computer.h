#ifndef FROG_BASIC_COMPUTER_H
#define FROG_BASIC_COMPUTER_H
#include <frog/basic.h>
#define COMPUTER_FILES 4
#define COMPUTER_BYTES 4096
#define COMPUTER_COMMAND 76
typedef struct {
    char names[COMPUTER_FILES][16];
    char files[COMPUTER_FILES][COMPUTER_BYTES];
    char editor[COMPUTER_BYTES], name[16], command[COMPUTER_COMMAND];
    unsigned lengths[COMPUTER_FILES], length, command_length, first_line;
    unsigned dirty, running, output_view, screen_dirty, output_row, output_col;
    unsigned head, tail, dropped, received, commands, starts;
    uint32_t deadline, now;
    uint8_t keys[64], scratch[256], screen[2400];
    char message[80];
    basic_vm vm;
} basic_computer;
void computer_init(basic_computer *c);
void computer_key(basic_computer *c, uint8_t key);
void computer_tick(basic_computer *c, uint32_t milliseconds);
#endif
