#ifndef FROG_DIRECTIONAL_INPUT_H
#define FROG_DIRECTIONAL_INPUT_H

#include <stdbool.h>
#include <frog/joystick.h>

/* Caller-owned state for the already debounced MMIO button. */
typedef struct {
    bool button_pressed;
    bool press_pending;
} frog_directional_input_t;

/* Non-null state required. A button held at init needs a fresh release/press. */
void frog_directional_input_init(frog_directional_input_t *input);
/* Sample during application delays to retain a short press until consumed. */
void frog_directional_input_sample(frog_directional_input_t *input);
bool frog_directional_input_take_press(frog_directional_input_t *input);

/* WASD, either case; other characters produce CENTER (no direction request). */
frog_input_direction_t frog_directional_input_key(char character);
/* Pass the last keyboard direction from this update, or CENTER if none.
 * Keyboard wins this update; otherwise sample the joystick. No key is consumed. */
frog_input_direction_t frog_directional_input_direction(
    frog_input_direction_t keyboard_direction
);

#endif
