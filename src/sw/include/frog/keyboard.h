#ifndef FROG_KEYBOARD_H
#define FROG_KEYBOARD_H

#include <stdbool.h>
#include <stdint.h>

typedef enum {
    FROG_KEY_UNKNOWN = 0,
    FROG_KEY_BACKSPACE = 0x0008,
    FROG_KEY_TAB = 0x0009,
    FROG_KEY_ENTER = 0x000d,
    FROG_KEY_ESCAPE = 0x001b,
    FROG_KEY_SPACE = 0x0020,
    FROG_KEY_LEFT_SHIFT = 0x0100,
    FROG_KEY_RIGHT_SHIFT,
    FROG_KEY_CAPS_LOCK,
    FROG_KEY_LEFT_CONTROL,
    FROG_KEY_RIGHT_CONTROL,
    FROG_KEY_LEFT_ALT,
    FROG_KEY_RIGHT_ALT,
    FROG_KEY_ARROW_UP,
    FROG_KEY_ARROW_DOWN,
    FROG_KEY_ARROW_LEFT,
    FROG_KEY_ARROW_RIGHT,
    FROG_KEY_HOME,
    FROG_KEY_END,
    FROG_KEY_INSERT,
    FROG_KEY_DELETE,
    FROG_KEY_PAGE_UP,
    FROG_KEY_PAGE_DOWN
} frog_key_code_t;

typedef struct {
    bool break_pending;
    bool extended_pending;
    bool left_shift;
    bool right_shift;
    bool caps_lock;
} frog_keyboard_state_t;

typedef struct {
    // Printable keys use unshifted ASCII identity; special keys use enum values.
    frog_key_code_t key;
    uint8_t scancode;
    // Nonzero only for a supported make event after Shift/Caps translation.
    uint8_t ascii;
    bool pressed;
    bool extended;
} frog_keyboard_event_t;

typedef enum {
    FROG_KEYBOARD_DECODE_PENDING = 0,
    FROG_KEYBOARD_DECODE_EVENT,
    FROG_KEYBOARD_DECODE_ERROR
} frog_keyboard_decode_result_t;

void frog_keyboard_init(frog_keyboard_state_t *state);

// Strict Set-2 grammar: byte, F0 byte, E0 byte, or E0 F0 byte.
frog_keyboard_decode_result_t frog_keyboard_decode_set2(
    frog_keyboard_state_t *state,
    uint8_t scancode_byte,
    frog_keyboard_event_t *event
);

// Prefix bytes return false after updating state; complete codes return events.
bool frog_keyboard_feed_set2(
    frog_keyboard_state_t *state,
    uint8_t scancode_byte,
    frog_keyboard_event_t *event
);

#endif /* FROG_KEYBOARD_H */
