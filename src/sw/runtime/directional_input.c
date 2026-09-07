#include <frog/directional_input.h>
#include <frog/mmio.h>

void frog_directional_input_init(frog_directional_input_t *input)
{
    input->button_pressed = frog_joystick_button_pressed() != 0u;
    input->press_pending = false;
}

void frog_directional_input_sample(frog_directional_input_t *input)
{
    bool pressed = frog_joystick_button_pressed() != 0u;
    if (pressed && !input->button_pressed) input->press_pending = true;
    input->button_pressed = pressed;
}

bool frog_directional_input_take_press(frog_directional_input_t *input)
{
    bool pending;
    frog_directional_input_sample(input);
    pending = input->press_pending;
    input->press_pending = false;
    return pending;
}

frog_input_direction_t frog_directional_input_key(char character)
{
    switch (character) {
    case 'w': case 'W': return FROG_INPUT_UP;
    case 's': case 'S': return FROG_INPUT_DOWN;
    case 'a': case 'A': return FROG_INPUT_LEFT;
    case 'd': case 'D': return FROG_INPUT_RIGHT;
    default: return FROG_INPUT_CENTER;
    }
}

frog_input_direction_t frog_directional_input_direction(
    frog_input_direction_t keyboard_direction
)
{
    return keyboard_direction != FROG_INPUT_CENTER ? keyboard_direction :
           frog_joystick_direction();
}
