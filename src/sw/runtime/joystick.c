#include <frog/joystick.h>

frog_input_direction_t frog_joystick_direction(void)
{
    int32_t dx = (int32_t)frog_joystick_x_read() - 1350;
    int32_t dy = (int32_t)frog_joystick_y_read() - 1360;
    int32_t ax = dx < 0 ? -dx : dx;
    int32_t ay = dy < 0 ? -dy : dy;
    if (ax < 450 && ay < 450) return FROG_INPUT_CENTER;
    if (ax >= ay) return dx < 0 ? FROG_INPUT_LEFT : FROG_INPUT_RIGHT;
    return dy < 0 ? FROG_INPUT_UP : FROG_INPUT_DOWN;
}

