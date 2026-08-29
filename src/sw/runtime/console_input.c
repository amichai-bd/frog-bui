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
    if (!frog_keyboard_feed_set2(&input->keyboard, scancode_byte, &event) ||
        !event.pressed || event.ascii == 0u) {
        return false;
    }
    if (character == NULL) {
        return false;
    }

    *character = (char)event.ascii;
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

void frog_ps2_input_init(frog_ps2_input_session_t *session)
{
    if (session == NULL) {
        return;
    }
    frog_console_input_init(&session->console);
    session->active = false;
    session->discarding = false;
    session->overflow_observed = false;
    session->last_error = FROG_PS2_INPUT_ERROR_NONE;
}

bool frog_ps2_input_begin(frog_ps2_input_session_t *session)
{
    if (session == NULL) {
        return false;
    }

    frog_ps2_set_enabled(false);
    frog_ps2_clear_fifo();
    frog_ps2_clear_errors();
    frog_console_input_init(&session->console);
    session->discarding = false;
    session->overflow_observed = false;
    session->last_error = FROG_PS2_INPUT_ERROR_NONE;
    session->active = true;
    frog_ps2_set_enabled(true);
    return true;
}

void frog_ps2_input_end(frog_ps2_input_session_t *session)
{
    if (session == NULL) {
        return;
    }
    frog_ps2_set_enabled(false);
    session->active = false;
}

static void frog_ps2_input_invalidate(
    frog_ps2_input_session_t *session,
    frog_ps2_input_error_t error
)
{
    session->discarding = true;
    session->last_error = error;
    frog_console_input_init(&session->console);
}

frog_ps2_char_result_t frog_ps2_input_try_getc(
    frog_ps2_input_session_t *session,
    char *character
)
{
    frog_ps2_entry_t entry;
    uint32_t status;

    if (session == NULL || character == NULL) {
        return FROG_PS2_CHAR_INVALID_ARGUMENT;
    }
    if (!session->active ||
        (frog_ps2_control_read_raw() &
         FROG_MMIO_PS2_CONTROL_ENABLE_MASK) == 0u) {
        return FROG_PS2_CHAR_DISABLED;
    }

    status = frog_ps2_status_read_raw();
    if ((status & FROG_MMIO_PS2_STATUS_OVERFLOW_MASK) != 0u &&
        !session->overflow_observed) {
        session->overflow_observed = true;
        frog_ps2_input_invalidate(session, FROG_PS2_INPUT_ERROR_OVERFLOW);
    }

    while (frog_ps2_try_read(&entry)) {
        char translated;

        if (entry.frame_error) {
            frog_ps2_input_invalidate(session, FROG_PS2_INPUT_ERROR_FRAME);
            continue;
        }
        if (entry.parity_error) {
            frog_ps2_input_invalidate(session, FROG_PS2_INPUT_ERROR_PARITY);
            continue;
        }
        if (!frog_console_input_feed_scancode(
                &session->console,
                entry.scan_code,
                &translated
            )) {
            continue;
        }
        if (session->discarding) {
            if (translated == '\r' || translated == '\n') {
                session->discarding = false;
                return FROG_PS2_CHAR_LINE_INVALID;
            }
            continue;
        }
        *character = translated;
        return FROG_PS2_CHAR_READY;
    }
    return FROG_PS2_CHAR_NONE;
}

bool frog_ps2_input_getc(void *context, char *character)
{
    frog_ps2_input_session_t *session =
        (frog_ps2_input_session_t *)context;

    for (;;) {
        frog_ps2_char_result_t result =
            frog_ps2_input_try_getc(session, character);

        if (result == FROG_PS2_CHAR_READY) {
            return true;
        }
        if (result != FROG_PS2_CHAR_NONE) {
            return false;
        }
    }
}
