#include <stdbool.h>
#include <stddef.h>

#include <frog/console_input.h>
#include <frog/ps2.h>
#include <frog/stdio.h>

typedef struct {
    frog_console_t console;
    frog_output_t output;
    frog_input_t input;
    frog_keyboard_input_t keyboard;
    char line[FROG_STDIO_LINE_CAPACITY];
    bool initialized;
} frog_stdio_state_t;

static frog_stdio_state_t frog_stdio_state;

static bool frog_stdio_getc(void *context, char *character)
{
    frog_stdio_state_t *state = (frog_stdio_state_t *)context;
    frog_keyboard_event_t event;

    if (state == NULL || character == NULL) {
        return false;
    }
    for (;;) {
        frog_keyboard_poll_result_t result =
            frog_keyboard_input_poll(&state->keyboard, &event);

        if (result == FROG_KEYBOARD_POLL_ERROR) {
            return false;
        }
        if (result == FROG_KEYBOARD_POLL_EVENT &&
            frog_console_input_feed_event(&event, character)) {
            // This echo is the FROG polling equivalent of a small TTY line
            // discipline. Scanning and Set-2 decoding remain source agnostic.
            (void)frog_console_putc(
                &state->console, *character == '\r' ? '\n' : *character
            );
            return true;
        }
    }
}

static void frog_stdio_configure(
    frog_scancode_source_config_t ps2,
    frog_scancode_source_config_t uart
)
{
    frog_console_init(&frog_stdio_state.console);
    (void)frog_console_output_init(
        &frog_stdio_state.output, &frog_stdio_state.console
    );
    frog_keyboard_input_init_sources(&frog_stdio_state.keyboard, ps2, uart);
    (void)frog_input_init(
        &frog_stdio_state.input,
        frog_stdio_getc,
        &frog_stdio_state,
        frog_stdio_state.line,
        sizeof(frog_stdio_state.line)
    );
    frog_stdio_state.initialized = true;
}

void frog_stdio_init(void)
{
    const frog_scancode_source_config_t ps2 = {
        frog_ps2_scancode_poll, frog_ps2_scancode_recover, NULL
    };
    const frog_scancode_source_config_t uart = {
        frog_uart_scancode_poll, frog_uart_scancode_recover, NULL
    };

    frog_ps2_set_enabled(true);
    frog_stdio_configure(ps2, uart);
    frog_keyboard_input_clear(&frog_stdio_state.keyboard);
}

void frog_stdio_init_sources(
    frog_scancode_source_config_t ps2,
    frog_scancode_source_config_t uart
)
{
    frog_stdio_configure(ps2, uart);
}

static void frog_stdio_ensure_initialized(void)
{
    if (!frog_stdio_state.initialized) {
        frog_stdio_init();
    }
}

int frog_vprintf(const char *format, va_list arguments)
{
    frog_stdio_ensure_initialized();
    return frog_output_vprintf(&frog_stdio_state.output, format, arguments);
}

int frog_printf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vprintf(format, arguments);
    va_end(arguments);
    return result;
}

int frog_vscanf(const char *format, va_list arguments)
{
    frog_stdio_ensure_initialized();
    return frog_input_vscanf(&frog_stdio_state.input, format, arguments);
}

int frog_scanf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vscanf(format, arguments);
    va_end(arguments);
    return result;
}
