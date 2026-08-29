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

typedef enum {
    FROG_PS2_CHAR_READY = 0,
    FROG_PS2_CHAR_NONE,
    FROG_PS2_CHAR_DISABLED,
    FROG_PS2_CHAR_LINE_INVALID,
    FROG_PS2_CHAR_INVALID_ARGUMENT
} frog_ps2_char_result_t;

typedef enum {
    FROG_PS2_INPUT_ERROR_NONE = 0,
    FROG_PS2_INPUT_ERROR_OVERFLOW,
    FROG_PS2_INPUT_ERROR_PARITY,
    FROG_PS2_INPUT_ERROR_FRAME
} frog_ps2_input_error_t;

typedef struct {
    frog_console_input_t console;
    bool active;
    bool discarding;
    bool overflow_observed;
    frog_ps2_input_error_t last_error;
} frog_ps2_input_session_t;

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

// A session is caller-owned. Begin enables reception after clearing stale
// input and errors; end disables reception while preserving diagnostics.
void frog_ps2_input_init(frog_ps2_input_session_t *session);
bool frog_ps2_input_begin(frog_ps2_input_session_t *session);
void frog_ps2_input_end(frog_ps2_input_session_t *session);
frog_ps2_char_result_t frog_ps2_input_try_getc(
    frog_ps2_input_session_t *session,
    char *character
);

// Blocking callback for frog_input_init. It spin-polls until a character is
// ready or the current line becomes unusable.
bool frog_ps2_input_getc(void *context, char *character);

#endif /* FROG_CONSOLE_INPUT_H */
