#include <stdarg.h>
#include <stddef.h>

#include <frog/console_input.h>
#include <frog/console_io.h>
#include <frog/stdio.h>

#define FROG_STDIO_LINE_CAPACITY 32u

static frog_console_t frog_stdio_console;
static frog_output_t frog_stdio_output;
static frog_ps2_input_session_t frog_stdio_ps2;
static frog_input_t frog_stdio_input;
static char frog_stdio_line[FROG_STDIO_LINE_CAPACITY];
static bool frog_stdio_ready;

void frog_stdio_init(void)
{
    frog_console_init(&frog_stdio_console);
    frog_console_clear(&frog_stdio_console);
    frog_ps2_input_init(&frog_stdio_ps2);
    frog_stdio_ready =
        frog_console_output_init(&frog_stdio_output, &frog_stdio_console) &&
        frog_input_init(
            &frog_stdio_input,
            frog_ps2_input_getc,
            &frog_stdio_ps2,
            frog_stdio_line,
            sizeof(frog_stdio_line)
        );
}

int printf(const char *format, ...)
{
    va_list arguments;
    int result;

    if (!frog_stdio_ready) {
        frog_stdio_init();
    }
    if (!frog_stdio_ready) {
        return FROG_IO_ERROR_OUTPUT;
    }
    va_start(arguments, format);
    result = frog_vprintf(&frog_stdio_output, format, arguments);
    va_end(arguments);
    return result;
}

static size_t frog_stdio_string_width(const char *format)
{
    size_t index = 1u;
    size_t width = 0u;

    if (format == NULL || format[0] != '%') {
        return 0u;
    }
    while (format[index] >= '0' && format[index] <= '9') {
        width = width * 10u + (size_t)(format[index++] - '0');
    }
    return format[index] == 's' && format[index + 1u] == '\0' ? width : 0u;
}

int scanf(const char *format, ...)
{
    va_list arguments;
    frog_scan_string_t destination;
    size_t width = frog_stdio_string_width(format);
    int result;

    if (!frog_stdio_ready) {
        frog_stdio_init();
    }
    if (!frog_stdio_ready || width == 0u ||
        width + 1u > FROG_STDIO_LINE_CAPACITY) {
        return FROG_IO_ERROR_FORMAT;
    }
    va_start(arguments, format);
    destination.data = va_arg(arguments, char *);
    va_end(arguments);
    destination.capacity = width + 1u;
    if (destination.data == NULL || !frog_ps2_input_begin(&frog_stdio_ps2)) {
        return FROG_IO_ERROR_INPUT;
    }
    result = frog_scanf(&frog_stdio_input, format, &destination);
    frog_ps2_input_end(&frog_stdio_ps2);
    return result;
}
