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
bool frog_console_input_feed_event(
    const frog_keyboard_event_t *event,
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

// Callback-compatible PS/2 source. Context must point to the console input
// whose Set-2 state is reset when a malformed FIFO entry is consumed.
bool frog_ps2_scancode_source(
    void *context,
    uint8_t *scancode_byte
);

// Poll through the state-aware PS/2 callback above.
size_t frog_console_input_poll_ps2(
    frog_console_input_t *input,
    char *buffer,
    size_t capacity
);

#endif /* FROG_CONSOLE_INPUT_H */
