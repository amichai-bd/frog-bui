#ifndef FROG_STDIO_H
#define FROG_STDIO_H

#include <stdarg.h>

#include <frog/console_io.h>
#include <frog/keyboard_input.h>

#define FROG_STDIO_LINE_CAPACITY 128u

// Initialize the default VGA output and unified polling keyboard input.
// This is a small FROG facade, not a hosted libc stdio implementation.
void frog_stdio_init(void);

// Alternate sources make the default facade deterministic in host tests.
void frog_stdio_init_sources(
    frog_scancode_source_config_t ps2,
    frog_scancode_source_config_t uart
);

int frog_printf(const char *format, ...);
int frog_vprintf(const char *format, va_list arguments);
int frog_scanf(const char *format, ...);
int frog_vscanf(const char *format, va_list arguments);

#endif /* FROG_STDIO_H */
