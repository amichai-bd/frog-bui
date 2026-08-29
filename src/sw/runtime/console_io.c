#include <frog/console_io.h>

#include <frog/vga_text.h>

#define FROG_I32_MAX_VALUE 2147483647u
#define FROG_I32_MIN_MAGNITUDE 2147483648u
#define FROG_DECIMAL_PLACE_COUNT 10u

static bool frog_is_space(char character)
{
    return character == ' ' || character == '\t' || character == '\n' ||
           character == '\r' || character == '\f' || character == '\v';
}

static bool frog_is_digit(char character)
{
    return character >= '0' && character <= '9';
}

static int frog_hex_digit(char character)
{
    if (character >= '0' && character <= '9') {
        return (int)(character - '0');
    }
    if (character >= 'a' && character <= 'f') {
        return (int)(character - 'a') + 10;
    }
    if (character >= 'A' && character <= 'F') {
        return (int)(character - 'A') + 10;
    }
    return -1;
}

bool frog_output_init(
    frog_output_t *output,
    frog_output_putc_t putc,
    void *context
)
{
    if (output == NULL || putc == NULL) {
        return false;
    }
    output->putc = putc;
    output->context = context;
    return true;
}

bool frog_input_init(
    frog_input_t *input,
    frog_input_getc_t getc,
    void *context,
    char *line_buffer,
    size_t line_capacity
)
{
    if (input == NULL || getc == NULL || line_buffer == NULL ||
        line_capacity == 0u ||
        line_capacity > (size_t)FROG_I32_MIN_MAGNITUDE) {
        return false;
    }
    input->getc = getc;
    input->context = context;
    input->line_buffer = line_buffer;
    input->line_capacity = line_capacity;
    input->line_buffer[0] = '\0';
    return true;
}

void frog_console_init(frog_console_t *console)
{
    if (console != NULL) {
        console->row = 0u;
        console->column = 0u;
        console->clipped = false;
    }
}

void frog_console_clear(frog_console_t *console)
{
    if (console == NULL) {
        return;
    }
    frog_vga_text_clear();
    frog_console_init(console);
}

bool frog_console_set_cursor(
    frog_console_t *console,
    size_t row,
    size_t column
)
{
    if (console == NULL || row >= FROG_VGA_TEXT_ROWS ||
        column >= FROG_VGA_TEXT_COLS) {
        return false;
    }
    console->row = row;
    console->column = column;
    console->clipped = false;
    return true;
}

bool frog_console_get_cursor(
    const frog_console_t *console,
    size_t *row,
    size_t *column
)
{
    if (console == NULL || row == NULL || column == NULL ||
        console->row >= FROG_VGA_TEXT_ROWS ||
        console->column >= FROG_VGA_TEXT_COLS) {
        return false;
    }
    *row = console->row;
    *column = console->column;
    return true;
}

static bool frog_console_advance(frog_console_t *console)
{
    if (console->column + 1u < FROG_VGA_TEXT_COLS) {
        ++console->column;
        return true;
    }
    if (console->row + 1u < FROG_VGA_TEXT_ROWS) {
        ++console->row;
        console->column = 0u;
        return true;
    }
    console->clipped = true;
    return false;
}

static bool frog_console_state_valid(const frog_console_t *console)
{
    return console != NULL && console->row < FROG_VGA_TEXT_ROWS &&
           console->column < FROG_VGA_TEXT_COLS;
}

static bool frog_console_printable(frog_console_t *console, char character)
{
    if (console->clipped || !frog_vga_text_write(
            console->row,
            console->column,
            (uint8_t)character
        )) {
        return false;
    }
    (void)frog_console_advance(console);
    return true;
}

bool frog_console_putc(frog_console_t *console, char character)
{
    size_t target_column;

    if (!frog_console_state_valid(console)) {
        return false;
    }
    if (character == '\r') {
        console->column = 0u;
        console->clipped = false;
        return true;
    }
    if (character == '\n') {
        if (console->row + 1u >= FROG_VGA_TEXT_ROWS) {
            console->clipped = true;
            return false;
        }
        ++console->row;
        console->column = 0u;
        console->clipped = false;
        return true;
    }
    if (character == '\b' || character == (char)0x7f) {
        if (console->clipped) {
            console->clipped = false;
        } else if (console->column > 0u) {
            --console->column;
        } else if (console->row > 0u) {
            --console->row;
            console->column = FROG_VGA_TEXT_COLS - 1u;
        }
        return frog_vga_text_write(
            console->row,
            console->column,
            (uint8_t)' '
        );
    }
    if (character == '\t') {
        target_column = console->column + FROG_CONSOLE_TAB_WIDTH;
        target_column -= target_column & (FROG_CONSOLE_TAB_WIDTH - 1u);
        do {
            if (!frog_console_printable(console, ' ')) {
                return false;
            }
        } while (!console->clipped && console->column != target_column &&
                 console->column != 0u);
        return true;
    }
    return frog_console_printable(console, character);
}

size_t frog_console_write_n(
    frog_console_t *console,
    const char *text,
    size_t length
)
{
    size_t written = 0u;

    if (console == NULL || text == NULL) {
        return 0u;
    }
    while (written < length && frog_console_putc(console, text[written])) {
        ++written;
    }
    return written;
}

size_t frog_console_write(frog_console_t *console, const char *text)
{
    size_t written = 0u;

    if (console == NULL || text == NULL) {
        return 0u;
    }
    while (text[written] != '\0' && frog_console_putc(console, text[written])) {
        ++written;
    }
    return written;
}

static bool frog_console_output_putc(void *context, char character)
{
    return frog_console_putc((frog_console_t *)context, character);
}

bool frog_console_output_init(
    frog_output_t *output,
    frog_console_t *console
)
{
    if (console == NULL) {
        return false;
    }
    return frog_output_init(output, frog_console_output_putc, console);
}

static bool frog_format_is_supported(const char *format)
{
    size_t index = 0u;

    if (format == NULL) {
        return false;
    }
    while (format[index] != '\0') {
        if (format[index++] != '%') {
            continue;
        }
        if (format[index] == '\0') {
            return false;
        }
        if (format[index] != 'c' && format[index] != 's' &&
            format[index] != 'd' && format[index] != 'u' &&
            format[index] != 'x' && format[index] != 'X' &&
            format[index] != '%') {
            return false;
        }
        ++index;
    }
    return true;
}

static int frog_emit_character(
    frog_output_t *output,
    char character,
    int *count
)
{
    if (*count == (int)FROG_I32_MAX_VALUE ||
        !output->putc(output->context, character)) {
        return FROG_IO_ERROR_OUTPUT;
    }
    ++*count;
    return 0;
}

static int frog_emit_string(
    frog_output_t *output,
    const char *text,
    int *count
)
{
    size_t index = 0u;

    if (text == NULL) {
        return FROG_IO_ERROR_INVALID_ARGUMENT;
    }
    while (text[index] != '\0') {
        if (frog_emit_character(output, text[index++], count) < 0) {
            return FROG_IO_ERROR_OUTPUT;
        }
    }
    return 0;
}

static int frog_emit_decimal(
    frog_output_t *output,
    uint32_t value,
    int *count
)
{
    static const uint32_t places[] = {
        1000000000u, 100000000u, 10000000u, 1000000u, 100000u,
        10000u, 1000u, 100u, 10u, 1u
    };
    bool started = false;
    size_t index;

    for (index = 0u; index < FROG_DECIMAL_PLACE_COUNT; ++index) {
        uint32_t digit = 0u;
        while (value >= places[index]) {
            value -= places[index];
            ++digit;
        }
        if (digit != 0u || started || places[index] == 1u) {
            started = true;
            if (frog_emit_character(output, (char)('0' + digit), count) < 0) {
                return FROG_IO_ERROR_OUTPUT;
            }
        }
    }
    return 0;
}

static int frog_emit_hex(
    frog_output_t *output,
    uint32_t value,
    bool uppercase,
    int *count
)
{
    const char *digits = uppercase ?
        "0123456789ABCDEF" : "0123456789abcdef";
    bool started = false;
    int shift;

    for (shift = 28; shift >= 0; shift -= 4) {
        uint32_t digit = (value >> (uint32_t)shift) & 0x0fu;
        if (digit != 0u || started || shift == 0) {
            started = true;
            if (frog_emit_character(output, digits[digit], count) < 0) {
                return FROG_IO_ERROR_OUTPUT;
            }
        }
    }
    return 0;
}

int frog_output_vprintf(
    frog_output_t *output,
    const char *format,
    va_list arguments
)
{
    size_t index = 0u;
    int count = 0;

    if (output == NULL || output->putc == NULL || format == NULL) {
        return FROG_IO_ERROR_INVALID_ARGUMENT;
    }
    if (!frog_format_is_supported(format)) {
        return FROG_IO_ERROR_FORMAT;
    }

    while (format[index] != '\0') {
        char conversion;
        int result;

        if (format[index] != '%') {
            if (frog_emit_character(output, format[index++], &count) < 0) {
                return FROG_IO_ERROR_OUTPUT;
            }
            continue;
        }
        conversion = format[++index];
        ++index;
        if (conversion == '%') {
            result = frog_emit_character(output, '%', &count);
        } else if (conversion == 'c') {
            result = frog_emit_character(
                output,
                (char)va_arg(arguments, int),
                &count
            );
        } else if (conversion == 's') {
            result = frog_emit_string(
                output,
                va_arg(arguments, const char *),
                &count
            );
        } else if (conversion == 'd') {
            int32_t signed_value = (int32_t)va_arg(arguments, int);
            uint32_t magnitude = (uint32_t)signed_value;
            result = 0;
            if (signed_value < 0) {
                result = frog_emit_character(output, '-', &count);
                magnitude = 0u - magnitude;
            }
            if (result == 0) {
                result = frog_emit_decimal(output, magnitude, &count);
            }
        } else if (conversion == 'u') {
            result = frog_emit_decimal(
                output,
                (uint32_t)va_arg(arguments, unsigned int),
                &count
            );
        } else {
            result = frog_emit_hex(
                output,
                (uint32_t)va_arg(arguments, unsigned int),
                conversion == 'X',
                &count
            );
        }
        if (result < 0) {
            return result;
        }
    }
    return count;
}

int frog_output_printf(frog_output_t *output, const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_output_vprintf(output, format, arguments);
    va_end(arguments);
    return result;
}

static frog_parse_result_t frog_parse_unsigned_decimal(
    const char *text,
    uint32_t maximum_tens,
    uint32_t maximum_last_digit,
    uint32_t *value
)
{
    size_t index = 0u;
    uint32_t parsed = 0u;

    if (text == NULL || value == NULL) {
        return FROG_PARSE_INVALID_ARGUMENT;
    }
    if (text[index] == '+') {
        ++index;
    } else if (text[index] == '-') {
        return FROG_PARSE_NEGATIVE_UNSIGNED;
    }
    if (text[index] == '\0') {
        return FROG_PARSE_EMPTY;
    }
    if (!frog_is_digit(text[index])) {
        return FROG_PARSE_INVALID;
    }
    while (frog_is_digit(text[index])) {
        uint32_t digit = (uint32_t)(text[index] - '0');
        if (parsed > maximum_tens ||
            (parsed == maximum_tens && digit > maximum_last_digit)) {
            return FROG_PARSE_OVERFLOW;
        }
        parsed = parsed * 10u + digit;
        ++index;
    }
    if (text[index] != '\0') {
        return FROG_PARSE_TRAILING_CHARACTERS;
    }
    *value = parsed;
    return FROG_PARSE_OK;
}

frog_parse_result_t frog_parse_i32(const char *text, int32_t *value)
{
    bool negative = false;
    uint32_t magnitude;
    frog_parse_result_t result;

    if (text == NULL || value == NULL) {
        return FROG_PARSE_INVALID_ARGUMENT;
    }
    if (*text == '-') {
        negative = true;
        ++text;
        if (*text == '+') {
            return FROG_PARSE_INVALID;
        }
    }
    result = frog_parse_unsigned_decimal(
        text,
        214748364u,
        negative ? 8u : 7u,
        &magnitude
    );
    if (result == FROG_PARSE_NEGATIVE_UNSIGNED) {
        return FROG_PARSE_INVALID;
    }
    if (result != FROG_PARSE_OK) {
        return result;
    }
    if (negative) {
        *value = magnitude == FROG_I32_MIN_MAGNITUDE ?
            (-2147483647 - 1) : -(int32_t)magnitude;
    } else {
        *value = (int32_t)magnitude;
    }
    return FROG_PARSE_OK;
}

frog_parse_result_t frog_parse_u32(const char *text, uint32_t *value)
{
    return frog_parse_unsigned_decimal(
        text,
        429496729u,
        5u,
        value
    );
}

frog_parse_result_t frog_parse_hex32(const char *text, uint32_t *value)
{
    size_t index = 0u;
    uint32_t parsed = 0u;
    bool saw_digit = false;

    if (text == NULL || value == NULL) {
        return FROG_PARSE_INVALID_ARGUMENT;
    }
    if (text[index] == '+') {
        ++index;
    } else if (text[index] == '-') {
        return FROG_PARSE_NEGATIVE_UNSIGNED;
    }
    if (text[index] == '0' &&
        (text[index + 1u] == 'x' || text[index + 1u] == 'X')) {
        index += 2u;
    }
    while (text[index] != '\0') {
        int digit = frog_hex_digit(text[index]);
        if (digit < 0) {
            return saw_digit ?
                FROG_PARSE_TRAILING_CHARACTERS : FROG_PARSE_INVALID;
        }
        if (parsed > (UINT32_MAX - (uint32_t)digit) >> 4u) {
            return FROG_PARSE_OVERFLOW;
        }
        parsed = (parsed << 4u) + (uint32_t)digit;
        saw_digit = true;
        ++index;
    }
    if (!saw_digit) {
        return FROG_PARSE_EMPTY;
    }
    *value = parsed;
    return FROG_PARSE_OK;
}

int frog_readline(frog_input_t *input, size_t *length)
{
    size_t used = 0u;
    size_t overflow = 0u;
    char character;

    if (input == NULL || input->getc == NULL || input->line_buffer == NULL ||
        input->line_capacity == 0u || length == NULL) {
        return FROG_IO_ERROR_INVALID_ARGUMENT;
    }
    input->line_buffer[0] = '\0';
    *length = 0u;
    for (;;) {
        if (!input->getc(input->context, &character)) {
            input->line_buffer[used] = '\0';
            return FROG_IO_ERROR_INPUT;
        }
        if (character == '\r' || character == '\n') {
            break;
        }
        if (character == '\b' || character == (char)0x7f) {
            if (overflow > 0u) {
                --overflow;
            } else if (used > 0u) {
                --used;
            }
            continue;
        }
        if (character == '\0') {
            input->line_buffer[used] = '\0';
            return FROG_IO_ERROR_INPUT;
        }
        if (used + 1u < input->line_capacity) {
            input->line_buffer[used++] = character;
        } else if (overflow != SIZE_MAX) {
            ++overflow;
        }
    }
    input->line_buffer[used] = '\0';
    *length = used;
    return overflow != 0u ? FROG_IO_ERROR_TRUNCATED : (int)used;
}

static bool frog_scan_format_is_supported(const char *format)
{
    size_t index = 0u;

    if (format == NULL) {
        return false;
    }
    while (format[index] != '\0') {
        bool has_width = false;
        uint32_t width = 0u;
        char conversion;

        if (format[index++] != '%') {
            continue;
        }
        if (format[index] == '%') {
            ++index;
            continue;
        }
        while (frog_is_digit(format[index])) {
            uint32_t digit = (uint32_t)(format[index] - '0');
            has_width = true;
            if (width > 429496729u ||
                (width == 429496729u && digit > 5u)) {
                return false;
            }
            width = width * 10u + digit;
            ++index;
        }
        conversion = format[index++];
        if (conversion == '\0' ||
            (conversion != 'c' && conversion != 'd' && conversion != 'u' &&
             conversion != 'x' && conversion != 's')) {
            return false;
        }
        if (conversion == 's') {
            if (!has_width || width == 0u) {
                return false;
            }
        } else if (has_width) {
            return false;
        }
    }
    return true;
}

static void frog_skip_input_space(const char *line, size_t *index)
{
    while (frog_is_space(line[*index])) {
        ++*index;
    }
}

static bool frog_copy_numeric_token(
    const char *line,
    size_t *index,
    char conversion,
    char *token,
    size_t capacity
)
{
    size_t used = 0u;
    size_t current = *index;

    if (line[current] == '+' || line[current] == '-') {
        if (used + 1u >= capacity) {
            return false;
        }
        token[used++] = line[current++];
    }
    if (conversion == 'x' && line[current] == '0' &&
        (line[current + 1u] == 'x' || line[current + 1u] == 'X')) {
        if (used + 2u >= capacity) {
            return false;
        }
        token[used++] = line[current++];
        token[used++] = line[current++];
    }
    while ((conversion == 'x' ? frog_hex_digit(line[current]) >= 0 :
            frog_is_digit(line[current]))) {
        if (used + 1u >= capacity) {
            return false;
        }
        token[used++] = line[current++];
    }
    token[used] = '\0';
    *index = current;
    return used != 0u;
}

static int frog_scan_line(
    const char *line,
    const char *format,
    va_list arguments
)
{
    size_t input_index = 0u;
    size_t format_index = 0u;
    int assignments = 0;

    while (format[format_index] != '\0') {
        char conversion;
        uint32_t width = 0u;

        if (frog_is_space(format[format_index])) {
            while (frog_is_space(format[format_index])) {
                ++format_index;
            }
            frog_skip_input_space(line, &input_index);
            continue;
        }
        if (format[format_index] != '%') {
            if (line[input_index] != format[format_index]) {
                return assignments;
            }
            ++input_index;
            ++format_index;
            continue;
        }
        ++format_index;
        if (format[format_index] == '%') {
            if (line[input_index] != '%') {
                return assignments;
            }
            ++input_index;
            ++format_index;
            continue;
        }
        while (frog_is_digit(format[format_index])) {
            width = width * 10u +
                    (uint32_t)(format[format_index++] - '0');
        }
        conversion = format[format_index++];
        if (conversion == 'c') {
            char *destination = va_arg(arguments, char *);
            if (line[input_index] == '\0' || destination == NULL) {
                return assignments;
            }
            *destination = line[input_index++];
            ++assignments;
            continue;
        }

        frog_skip_input_space(line, &input_index);
        if (conversion == 's') {
            frog_scan_string_t *destination =
                va_arg(arguments, frog_scan_string_t *);
            size_t copied = 0u;

            if (destination == NULL || destination->data == NULL ||
                destination->capacity == 0u ||
                (size_t)width >= destination->capacity ||
                line[input_index] == '\0') {
                return assignments;
            }
            while (copied < (size_t)width &&
                   line[input_index] != '\0' &&
                   !frog_is_space(line[input_index])) {
                destination->data[copied++] = line[input_index++];
            }
            if (copied == 0u) {
                return assignments;
            }
            destination->data[copied] = '\0';
            ++assignments;
            continue;
        }
        {
            char token[16];
            bool token_ok = frog_copy_numeric_token(
                line,
                &input_index,
                conversion,
                token,
                sizeof(token)
            );
            if (!token_ok) {
                return assignments;
            }
            if (conversion == 'd') {
                int32_t *destination = va_arg(arguments, int32_t *);
                int32_t parsed;
                if (destination == NULL ||
                    frog_parse_i32(token, &parsed) != FROG_PARSE_OK) {
                    return assignments;
                }
                *destination = parsed;
            } else {
                uint32_t *destination = va_arg(arguments, uint32_t *);
                uint32_t parsed;
                frog_parse_result_t result = conversion == 'x' ?
                    frog_parse_hex32(token, &parsed) :
                    frog_parse_u32(token, &parsed);
                if (destination == NULL || result != FROG_PARSE_OK) {
                    return assignments;
                }
                *destination = parsed;
            }
            ++assignments;
        }
    }
    return assignments;
}

int frog_input_vscanf(
    frog_input_t *input,
    const char *format,
    va_list arguments
)
{
    size_t length;
    int line_result;

    if (input == NULL || format == NULL) {
        return FROG_IO_ERROR_INVALID_ARGUMENT;
    }
    if (!frog_scan_format_is_supported(format)) {
        return FROG_IO_ERROR_FORMAT;
    }
    line_result = frog_readline(input, &length);
    if (line_result < 0) {
        return line_result;
    }
    (void)length;
    return frog_scan_line(input->line_buffer, format, arguments);
}

int frog_input_scanf(frog_input_t *input, const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_input_vscanf(input, format, arguments);
    va_end(arguments);
    return result;
}
