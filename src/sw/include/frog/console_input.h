#ifndef FROG_CONSOLE_INPUT_H
#define FROG_CONSOLE_INPUT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/keyboard.h>

typedef bool (*frog_console_scancode_source_t)(
    void *context,
    uint8_t *scancode_byte
);

typedef struct {
    frog_keyboard_state_t keyboard;
} frog_console_input_t;

void frog_console_input_init(frog_console_input_t *input);
bool frog_console_input_feed_scancode(
    frog_console_input_t *input,
    uint8_t scancode_byte,
    char *character
);

// Stop when the source is empty or exactly capacity characters exist.
size_t frog_console_input_poll(
    frog_console_input_t *input,
    frog_console_scancode_source_t source,
    void *context,
    char *buffer,
    size_t capacity
);

// Poll the implemented PS/2 MMIO FIFO and reset translation state after a
// malformed entry so later clean bytes cannot inherit a stale prefix/modifier.
size_t frog_console_input_poll_ps2(
    frog_console_input_t *input,
    char *buffer,
    size_t capacity
);

#endif /* FROG_CONSOLE_INPUT_H */
