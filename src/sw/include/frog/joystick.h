#ifndef FROG_JOYSTICK_H
#define FROG_JOYSTICK_H

/* Raw X/Y reads and the debounced button level are provided by mmio.h. */
#include <frog/mmio.h>

/* Shared direction vocabulary; independent of keyboard arbitration. */
typedef enum {
    FROG_INPUT_CENTER,
    FROG_INPUT_UP,
    FROG_INPUT_DOWN,
    FROG_INPUT_LEFT,
    FROG_INPUT_RIGHT
} frog_input_direction_t;

/* Verified 3.3 V DE10-Lite joystick: centers 1350/1360, dead zone 450.
 * Dominant axis wins; exact diagonal ties use X. */
frog_input_direction_t frog_joystick_direction(void);

#endif
