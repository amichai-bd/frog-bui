#include <frog/console_input.h>
#include <frog/ps2.h>

void frog_console_input_init(frog_console_input_t *input)
{
    if (input != NULL) {
        frog_keyboard_init(&input->keyboard);
    }
}

bool frog_console_input_feed_scancode(
    frog_console_input_t *input,
    uint8_t scancode_byte,
    char *character
)
{
    frog_keyboard_event_t event;

    if (input == NULL) {
        return false;
    }
    if (!frog_keyboard_feed_set2(&input->keyboard, scancode_byte, &event)) {
        return false;
    }
    return frog_console_input_feed_event(&event, character);
}

bool frog_console_input_feed_event(
    const frog_keyboard_event_t *event,
    char *character
)
{
    if (event == NULL || !event->pressed || event->ascii == 0u) {
        return false;
    }
    if (character == NULL) {
        return false;
    }

    *character = (char)event->ascii;
    return true;
}

size_t frog_console_input_poll(
    frog_console_input_t *input,
    frog_console_scancode_source_t source,
    void *context,
    char *buffer,
    size_t capacity
)
{
    size_t count = 0u;
    uint8_t scancode_byte;

    if (input == NULL || source == NULL || buffer == NULL) {
        return 0u;
    }

    while (count < capacity && source(context, &scancode_byte)) {
        if (frog_console_input_feed_scancode(
                input,
                scancode_byte,
                &buffer[count]
            )) {
            ++count;
        }
    }
    return count;
}

bool frog_ps2_scancode_source(
    void *context,
    uint8_t *scancode_byte
)
{
    frog_console_input_t *input = (frog_console_input_t *)context;
    frog_ps2_entry_t entry;

    if (input == NULL || scancode_byte == NULL ||
        !frog_ps2_try_read(&entry)) {
        return false;
    }
    if (entry.parity_error || entry.frame_error) {
        // The dropped byte may have been an F0/E0 prefix or modifier edge.
        frog_keyboard_init(&input->keyboard);
        return false;
    }

    *scancode_byte = entry.scan_code;
    return true;
}

size_t frog_console_input_poll_ps2(
    frog_console_input_t *input,
    char *buffer,
    size_t capacity
)
{
    return frog_console_input_poll(
        input,
        frog_ps2_scancode_source,
        input,
        buffer,
        capacity
    );
}
