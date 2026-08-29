#ifndef FROG_KEYBOARD_INPUT_H
#define FROG_KEYBOARD_INPUT_H

#include <stdint.h>

#include <frog/keyboard.h>

typedef enum {
    FROG_SCANCODE_EMPTY = 0,
    FROG_SCANCODE_BYTE,
    FROG_SCANCODE_ERROR
} frog_scancode_result_t;

typedef frog_scancode_result_t (*frog_scancode_source_t)(
    void *context,
    uint8_t *scancode_byte
);
typedef void (*frog_scancode_recover_t)(void *context);

typedef struct {
    frog_scancode_source_t poll;
    frog_scancode_recover_t recover;
    void *context;
} frog_scancode_source_config_t;

typedef enum {
    FROG_KEYBOARD_SOURCE_NONE = 0,
    FROG_KEYBOARD_SOURCE_PS2,
    FROG_KEYBOARD_SOURCE_UART
} frog_keyboard_source_t;

typedef enum {
    FROG_KEYBOARD_POLL_EMPTY = 0,
    FROG_KEYBOARD_POLL_EVENT,
    FROG_KEYBOARD_POLL_ERROR
} frog_keyboard_poll_result_t;

typedef struct {
    frog_keyboard_state_t keyboard;
    frog_scancode_source_config_t ps2;
    frog_scancode_source_config_t uart;
    frog_keyboard_source_t owner;
    frog_keyboard_source_t next_source;
} frog_keyboard_input_t;

// Platform initialization hides the physical PS/2/UART choice from callers.
void frog_keyboard_input_init(frog_keyboard_input_t *input);

// Alternate sources support deterministic host tests and other transports.
void frog_keyboard_input_init_sources(
    frog_keyboard_input_t *input,
    frog_scancode_source_config_t ps2,
    frog_scancode_source_config_t uart
);

// Reset preserves configured sources and recovers an active owner before
// discarding decoder/modifier state. Call only after initialization.
void frog_keyboard_input_reset(frog_keyboard_input_t *input);

// Recover both configured sources, then reset decoder/modifier/owner state.
void frog_keyboard_input_clear(frog_keyboard_input_t *input);

frog_keyboard_poll_result_t frog_keyboard_input_poll(
    frog_keyboard_input_t *input,
    frog_keyboard_event_t *event
);

frog_scancode_result_t frog_ps2_scancode_poll(
    void *context,
    uint8_t *scancode_byte
);
frog_scancode_result_t frog_uart_scancode_poll(
    void *context,
    uint8_t *scancode_byte
);
void frog_ps2_scancode_recover(void *context);
void frog_uart_scancode_recover(void *context);

#endif /* FROG_KEYBOARD_INPUT_H */
