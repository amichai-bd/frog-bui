#ifndef FROG_CONSOLE_IO_H
#define FROG_CONSOLE_IO_H

#include <stdbool.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>

// Negative return values shared by formatted and line-oriented I/O.
#define FROG_IO_ERROR_INVALID_ARGUMENT (-1)
#define FROG_IO_ERROR_FORMAT           (-2)
#define FROG_IO_ERROR_OUTPUT           (-3)
#define FROG_IO_ERROR_INPUT            (-4)
#define FROG_IO_ERROR_TRUNCATED        (-5)

#define FROG_CONSOLE_TAB_WIDTH 4u

typedef bool (*frog_output_putc_t)(void *context, char character);
typedef bool (*frog_input_getc_t)(void *context, char *character);

typedef struct {
    frog_output_putc_t putc;
    void *context;
} frog_output_t;

typedef struct {
    frog_input_getc_t getc;
    void *context;
    char *line_buffer;
    size_t line_capacity;
} frog_input_t;

typedef struct {
    size_t row;
    size_t column;
    bool clipped;
} frog_console_t;

typedef struct {
    char *data;
    size_t capacity;
} frog_scan_string_t;

typedef enum {
    FROG_PARSE_OK = 0,
    FROG_PARSE_INVALID_ARGUMENT,
    FROG_PARSE_EMPTY,
    FROG_PARSE_INVALID,
    FROG_PARSE_TRAILING_CHARACTERS,
    FROG_PARSE_NEGATIVE_UNSIGNED,
    FROG_PARSE_OVERFLOW
} frog_parse_result_t;

bool frog_output_init(
    frog_output_t *output,
    frog_output_putc_t putc,
    void *context
);
bool frog_input_init(
    frog_input_t *input,
    frog_input_getc_t getc,
    void *context,
    char *line_buffer,
    size_t line_capacity
);

// VGA cursor state is caller-owned. Init does not alter display memory; clear
// blanks the visible 80x30 grid and resets the cursor.
void frog_console_init(frog_console_t *console);
void frog_console_clear(frog_console_t *console);
bool frog_console_set_cursor(
    frog_console_t *console,
    size_t row,
    size_t column
);
bool frog_console_get_cursor(
    const frog_console_t *console,
    size_t *row,
    size_t *column
);
bool frog_console_putc(frog_console_t *console, char character);
size_t frog_console_write(frog_console_t *console, const char *text);
size_t frog_console_write_n(
    frog_console_t *console,
    const char *text,
    size_t length
);
bool frog_console_output_init(
    frog_output_t *output,
    frog_console_t *console
);

// Required subset: %c, %s, %d, %u, %x, %X, and %%. Unsupported syntax is
// rejected before output. Success returns the accepted character count.
int frog_output_printf(frog_output_t *output, const char *format, ...);
int frog_output_vprintf(
    frog_output_t *output,
    const char *format,
    va_list arguments
);

frog_parse_result_t frog_parse_i32(const char *text, int32_t *value);
frog_parse_result_t frog_parse_u32(const char *text, uint32_t *value);
frog_parse_result_t frog_parse_hex32(const char *text, uint32_t *value);

// Read one CR/LF-terminated line into input->line_buffer. Backspace and DEL
// remove one buffered character. The terminating character is not stored.
int frog_readline(frog_input_t *input, size_t *length);

// Required subset: %c, %d, %u, %x, and width-bounded %s. A %s argument is a
// frog_scan_string_t *, not a bare pointer, and width must be below capacity.
int frog_input_scanf(frog_input_t *input, const char *format, ...);
int frog_input_vscanf(
    frog_input_t *input,
    const char *format,
    va_list arguments
);

#endif /* FROG_CONSOLE_IO_H */
