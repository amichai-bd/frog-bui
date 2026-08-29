#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_io.h>
#include <frog/vga_text.h>

typedef struct {
    char *buffer;
    size_t capacity;
    size_t length;
} frog_smoke_output_t;

typedef struct {
    const char *bytes;
    size_t count;
    size_t index;
} frog_smoke_input_t;

static bool frog_smoke_output_putc(void *context, char character)
{
    frog_smoke_output_t *output = (frog_smoke_output_t *)context;

    if (output == NULL || output->buffer == NULL ||
        output->length + 1u >= output->capacity) {
        return false;
    }
    output->buffer[output->length++] = character;
    output->buffer[output->length] = '\0';
    return true;
}

static bool frog_smoke_input_getc(void *context, char *character)
{
    frog_smoke_input_t *input = (frog_smoke_input_t *)context;

    if (input == NULL || character == NULL || input->index >= input->count) {
        return false;
    }
    *character = input->bytes[input->index++];
    return true;
}

static bool frog_smoke_string_equal(const char *left, const char *right)
{
    size_t index = 0u;

    if (left == NULL || right == NULL) {
        return false;
    }
    while (left[index] != '\0' && left[index] == right[index]) {
        ++index;
    }
    return left[index] == right[index];
}

static uint32_t frog_console_cursor_smoke(void)
{
    frog_console_t console;
    frog_output_t output;
    size_t row;
    size_t column;
    uint8_t codepoint;
    uint32_t errors = 0u;

    frog_console_init(&console);
    frog_console_clear(&console);
    if (!frog_console_get_cursor(&console, &row, &column) ||
        row != 0u || column != 0u || console.clipped ||
        !frog_vga_text_read(0u, 0u, &codepoint) || codepoint != (uint8_t)' ' ||
        !frog_vga_text_read(
            FROG_VGA_TEXT_ROWS - 1u,
            FROG_VGA_TEXT_COLS - 1u,
            &codepoint
        ) || codepoint != (uint8_t)' ') {
        ++errors;
    }
    console.row = FROG_VGA_TEXT_ROWS;
    row = 7u;
    column = 9u;
    if (frog_console_putc(&console, '\r') ||
        frog_console_get_cursor(&console, &row, &column) ||
        row != 7u || column != 9u ||
        frog_console_get_cursor(NULL, &row, &column) ||
        frog_console_get_cursor(&console, NULL, &column) ||
        frog_console_set_cursor(NULL, 0u, 0u)) {
        ++errors;
    }
    frog_console_init(&console);
    if (frog_console_set_cursor(&console, FROG_VGA_TEXT_ROWS, 0u) ||
        !frog_console_get_cursor(&console, &row, &column) ||
        row != 0u || column != 0u) {
        ++errors;
    }
    if (!frog_console_set_cursor(&console, 0u, FROG_VGA_TEXT_COLS - 1u) ||
        !frog_console_putc(&console, 'A') || console.row != 1u ||
        console.column != 0u ||
        !frog_vga_text_read(0u, FROG_VGA_TEXT_COLS - 1u, &codepoint) ||
        codepoint != (uint8_t)'A') {
        ++errors;
    }
    if (!frog_console_putc(&console, '\n') || console.row != 2u ||
        console.column != 0u || !frog_console_putc(&console, '\t') ||
        console.column != FROG_CONSOLE_TAB_WIDTH ||
        !frog_console_putc(&console, 'X') || console.column != 5u ||
        !frog_console_putc(&console, '\b') || console.column != 4u ||
        !frog_vga_text_read(2u, 4u, &codepoint) || codepoint != (uint8_t)' ' ||
        !frog_console_putc(&console, '\r') || console.column != 0u) {
        ++errors;
    }
    if (!frog_console_set_cursor(&console, 1u, 0u) ||
        !frog_console_putc(&console, '\b') || console.row != 0u ||
        console.column != FROG_VGA_TEXT_COLS - 1u) {
        ++errors;
    }
    if (!frog_console_set_cursor(
            &console,
            FROG_VGA_TEXT_ROWS - 1u,
            FROG_VGA_TEXT_COLS - 1u
        ) || !frog_console_putc(&console, 'Z') || !console.clipped ||
        frog_console_putc(&console, 'Q') ||
        !frog_console_putc(&console, '\b') || console.clipped ||
        !frog_vga_text_read(
            FROG_VGA_TEXT_ROWS - 1u,
            FROG_VGA_TEXT_COLS - 1u,
            &codepoint
        ) || codepoint != (uint8_t)' ') {
        ++errors;
    }
    if (!frog_console_set_cursor(&console, 5u, FROG_VGA_TEXT_COLS - 2u) ||
        frog_console_write(&console, "ABC") != 3u ||
        console.row != 6u || console.column != 1u ||
        !frog_vga_text_read(6u, 0u, &codepoint) || codepoint != (uint8_t)'C') {
        ++errors;
    }
    if (!frog_console_output_init(&output, &console) ||
        frog_output_printf(&output, "=%u", 0u) != 2 ||
        !frog_vga_text_read(6u, 2u, &codepoint) || codepoint != (uint8_t)'0') {
        ++errors;
    }
    return errors;
}

static uint32_t frog_format_smoke(void)
{
    char buffer[128];
    char tiny[2];
    frog_smoke_output_t sink = {buffer, sizeof(buffer), 0u};
    frog_smoke_output_t tiny_sink = {tiny, sizeof(tiny), 0u};
    frog_output_t output;
    frog_output_t limited;
    int count;
    uint32_t errors = 0u;

    buffer[0] = '\0';
    tiny[0] = '\0';
    if (!frog_output_init(&output, frog_smoke_output_putc, &sink) ||
        !frog_output_init(&limited, frog_smoke_output_putc, &tiny_sink) ||
        frog_output_init(NULL, frog_smoke_output_putc, &sink) ||
        frog_output_init(&output, NULL, &sink)) {
        return 1u;
    }
    count = frog_output_printf(
        &output,
        "%c %s %d %u %x %x %X %%",
        'Z',
        "frog",
        (int32_t)(-2147483647 - 1),
        UINT32_MAX,
        0u,
        0x89abcdefu,
        0x89abcdefu
    );
    if (count != 51 || !frog_smoke_string_equal(
            buffer,
            "Z frog -2147483648 4294967295 0 89abcdef 89ABCDEF %"
        )) {
        ++errors;
    }
    sink.length = 0u;
    buffer[0] = '\0';
    if (frog_output_printf(
            &output,
            "%d %d %u",
            (int32_t)0,
            (int32_t)2147483647,
            (uint32_t)0
        ) != 14 || !frog_smoke_string_equal(buffer, "0 2147483647 0")) {
        ++errors;
    }
    sink.length = 0u;
    buffer[0] = '\0';
    if (frog_output_printf(&output, "%08x", 1u) != FROG_IO_ERROR_FORMAT ||
        sink.length != 0u ||
        frog_output_printf(&output, "%s", (const char *)NULL) !=
            FROG_IO_ERROR_INVALID_ARGUMENT ||
        frog_output_printf(&limited, "%s", "AB") != FROG_IO_ERROR_OUTPUT ||
        tiny_sink.length != 1u || tiny[0] != 'A') {
        ++errors;
    }
    return errors;
}

static uint32_t frog_parse_smoke(void)
{
    int32_t signed_value = 123;
    uint32_t unsigned_value = 123u;
    uint32_t errors = 0u;

    if (frog_parse_i32("-2147483648", &signed_value) != FROG_PARSE_OK ||
        signed_value != (-2147483647 - 1) ||
        frog_parse_i32("2147483647", &signed_value) != FROG_PARSE_OK ||
        signed_value != 2147483647 ||
        frog_parse_i32("0", &signed_value) != FROG_PARSE_OK || signed_value != 0) {
        ++errors;
    }
    signed_value = 77;
    if (frog_parse_i32("2147483648", &signed_value) != FROG_PARSE_OVERFLOW ||
        signed_value != 77 ||
        frog_parse_i32("-2147483649", &signed_value) != FROG_PARSE_OVERFLOW ||
        frog_parse_i32("", &signed_value) != FROG_PARSE_EMPTY ||
        frog_parse_i32("+", &signed_value) != FROG_PARSE_EMPTY ||
        frog_parse_i32("--1", &signed_value) != FROG_PARSE_INVALID ||
        frog_parse_i32("12z", &signed_value) !=
            FROG_PARSE_TRAILING_CHARACTERS ||
        frog_parse_i32(NULL, &signed_value) !=
            FROG_PARSE_INVALID_ARGUMENT) {
        ++errors;
    }
    if (frog_parse_u32("4294967295", &unsigned_value) != FROG_PARSE_OK ||
        unsigned_value != UINT32_MAX ||
        frog_parse_u32("0", &unsigned_value) != FROG_PARSE_OK ||
        unsigned_value != 0u) {
        ++errors;
    }
    unsigned_value = 99u;
    if (frog_parse_u32("4294967296", &unsigned_value) != FROG_PARSE_OVERFLOW ||
        unsigned_value != 99u ||
        frog_parse_u32("-1", &unsigned_value) !=
            FROG_PARSE_NEGATIVE_UNSIGNED ||
        frog_parse_u32("x", &unsigned_value) != FROG_PARSE_INVALID) {
        ++errors;
    }
    if (frog_parse_hex32("0xffffffff", &unsigned_value) != FROG_PARSE_OK ||
        unsigned_value != UINT32_MAX ||
        frog_parse_hex32("0", &unsigned_value) != FROG_PARSE_OK ||
        unsigned_value != 0u) {
        ++errors;
    }
    unsigned_value = 55u;
    if (frog_parse_hex32("100000000", &unsigned_value) !=
            FROG_PARSE_OVERFLOW || unsigned_value != 55u ||
        frog_parse_hex32("0x", &unsigned_value) != FROG_PARSE_EMPTY ||
        frog_parse_hex32("-f", &unsigned_value) !=
            FROG_PARSE_NEGATIVE_UNSIGNED ||
        frog_parse_hex32("ffg", &unsigned_value) !=
            FROG_PARSE_TRAILING_CHARACTERS) {
        ++errors;
    }
    return errors;
}

static bool frog_smoke_init_input(
    frog_input_t *input,
    frog_smoke_input_t *source,
    const char *bytes,
    size_t count,
    char *line,
    size_t capacity
)
{
    source->bytes = bytes;
    source->count = count;
    source->index = 0u;
    return frog_input_init(
        input,
        frog_smoke_input_getc,
        source,
        line,
        capacity
    );
}

static uint32_t frog_line_and_scan_smoke(void)
{
    static const char edited[] = "ab\bcd\n";
    static const char long_line[] = "12345\n";
    static const char edited_overflow[] = "1234\b\n";
    static const char empty_line[] = "\n";
    static const char incomplete_line[] = "abc";
    static const char scan_line[] =
        "Q -2147483648 4294967295 ffffffff frogmore\n";
    static const char partial_line[] = "7 nope\n";
    static const char overflow_line[] = "4294967296\n";
    static const char negative_line[] = "-1\n";
    static const char word_line[] = "frog\n";
    char line[64];
    char short_line[4];
    char word[5] = "xxxx";
    char small_word[4] = "yyy";
    frog_scan_string_t bounded_word = {word, sizeof(word)};
    frog_scan_string_t too_small = {small_word, sizeof(small_word)};
    frog_smoke_input_t source;
    frog_input_t input;
    size_t length;
    char character = '?';
    int32_t signed_value = 0;
    uint32_t unsigned_value = 0u;
    uint32_t hex_value = 0u;
    uint32_t second = 88u;
    uint32_t errors = 0u;

    if (!frog_smoke_init_input(
            &input, &source, edited, sizeof(edited) - 1u,
            line, sizeof(line)
        ) || frog_readline(&input, &length) != 3 || length != 3u ||
        !frog_smoke_string_equal(line, "acd")) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, long_line, sizeof(long_line) - 1u,
            short_line, sizeof(short_line)
        ) || frog_readline(&input, &length) != FROG_IO_ERROR_TRUNCATED ||
        length != 3u || !frog_smoke_string_equal(short_line, "123")) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, edited_overflow, sizeof(edited_overflow) - 1u,
            short_line, sizeof(short_line)
        ) || frog_readline(&input, &length) != 3 || length != 3u ||
        !frog_smoke_string_equal(short_line, "123")) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, empty_line, sizeof(empty_line) - 1u,
            line, sizeof(line)
        ) || frog_readline(&input, &length) != 0 || length != 0u ||
        line[0] != '\0') {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, incomplete_line, sizeof(incomplete_line) - 1u,
            line, sizeof(line)
        ) || frog_readline(&input, &length) != FROG_IO_ERROR_INPUT ||
        frog_input_init(NULL, frog_smoke_input_getc, &source,
                        line, sizeof(line)) ||
        frog_input_init(&input, NULL, &source, line, sizeof(line)) ||
        frog_input_init(&input, frog_smoke_input_getc, &source, NULL, 0u)) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, scan_line, sizeof(scan_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(
            &input,
            "%c %d %u %x %4s",
            &character,
            &signed_value,
            &unsigned_value,
            &hex_value,
            &bounded_word
        ) != 5 || character != 'Q' ||
        signed_value != (-2147483647 - 1) || unsigned_value != UINT32_MAX ||
        hex_value != UINT32_MAX || !frog_smoke_string_equal(word, "frog")) {
        ++errors;
    }
    unsigned_value = 77u;
    second = 88u;
    if (!frog_smoke_init_input(
            &input, &source, partial_line, sizeof(partial_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(&input, "%u %u", &unsigned_value, &second) != 1 ||
        unsigned_value != 7u || second != 88u) {
        ++errors;
    }
    unsigned_value = 77u;
    if (!frog_smoke_init_input(
            &input, &source, overflow_line, sizeof(overflow_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(&input, "%u", &unsigned_value) != 0 ||
        unsigned_value != 77u) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, negative_line, sizeof(negative_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(&input, "%u", &unsigned_value) != 0) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, word_line, sizeof(word_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(&input, "%s", &bounded_word) !=
            FROG_IO_ERROR_FORMAT || source.index != 0u ||
        frog_input_scanf(&input, "%2u", &unsigned_value) != FROG_IO_ERROR_FORMAT ||
        frog_input_scanf(&input, "%ld", &signed_value) != FROG_IO_ERROR_FORMAT) {
        ++errors;
    }
    if (!frog_smoke_init_input(
            &input, &source, word_line, sizeof(word_line) - 1u,
            line, sizeof(line)
        ) || frog_input_scanf(&input, "%4s", &too_small) != 0 ||
        !frog_smoke_string_equal(small_word, "yyy")) {
        ++errors;
    }
    return errors;
}

uint32_t frog_console_io_smoke(void)
{
    return frog_console_cursor_smoke() +
           frog_format_smoke() +
           frog_parse_smoke() +
           frog_line_and_scan_smoke();
}
