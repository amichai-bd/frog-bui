/*
 * Self-contained teaching version: no C or FROG headers. crt0.S still sets
 * SP, clears BSS, and calls main; frog.ld still owns the memory layout.
 *
 * Physical PS/2 hardware before software:
 *   1. Two flip-flops synchronize asynchronous PS2_CLK and PS2_DAT into the
 *      25 MHz SoC domain. This is CDC protection, not scan-code decoding.
 *   2. Falling PS/2-clock edges shift start, eight LSB-first data bits, odd
 *      parity, and stop into a serial-to-parallel register.
 *   3. Frame/parity checks accompany the completed 8-bit Set-2 scan code.
 *   4. Hardware pushes {frame_error, parity_error, scan_code} into an
 *      eight-entry FIFO. If full, the newest frame is dropped and overflow is
 *      sticky. An accepted PS2_DATA MMIO read pops the oldest entry.
 *
 * Host UART hardware before software:
 *   1. The UART RX synchronizer and serial receiver reconstruct 8-N-1 bytes.
 *   2. The packet parser checks SOF, version, length, and CRC.
 *   3. APPLICATION_INPUT payload bytes enter a separate 16-byte FIFO. An
 *      accepted RX_DATA MMIO read pops one Set-2 byte; full input is rejected.
 *
 * Software below polls both FIFOs, preserves one source across E0/F0 prefix
 * sequences, translates complete Set-2 events to ASCII, echoes through VGA,
 * stores an editable line in stack memory, and finally copies the scanned name
 * into main's caller-owned array. main never branches on PS/2 versus UART.
 */

typedef unsigned int u32;
typedef unsigned char u8;
typedef unsigned int size_t;
typedef int bool;
typedef __builtin_va_list va_list;

#define true 1
#define false 0
#define NULL ((void *)0)
#define va_start(list, last) __builtin_va_start(list, last)
#define va_arg(list, type) __builtin_va_arg(list, type)
#define va_end(list) __builtin_va_end(list)

#define MMIO_BASE           0x20000000u
#define VGA_TEXT_BASE       0x20001000u
#define UART_STATUS         0x00u
#define UART_CONTROL        0x04u
#define UART_RX_DATA        0x08u
#define UART_READY          0x001u
#define UART_OVERFLOW       0x200u
#define UART_CLEAR_RX       0x1u
#define UART_CLEAR_ERRORS   0x2u
#define PS2_DATA            0x4cu
#define PS2_STATUS          0x50u
#define PS2_CONTROL         0x54u
#define PS2_VALID           0x001u
#define PS2_ERROR           0x400u
#define PS2_DATA_PARITY     0x100u
#define PS2_DATA_FRAME      0x200u
#define PS2_ENABLE          0x1u
#define PS2_CLEAR_FIFO      0x2u
#define PS2_CLEAR_ERRORS    0x4u
#define VGA_COLS            80u
#define VGA_ROWS            30u
#define SOURCE_NONE         0u
#define SOURCE_PS2          1u
#define SOURCE_UART         2u
#define SCANCODE_EMPTY      0
#define SCANCODE_BYTE       1
#define SCANCODE_ERROR      2
#define DECODE_PENDING      0
#define DECODE_EVENT        1
#define DECODE_ERROR        2

volatile u32 frog_demo_signature
    __attribute__((section(".frog_signature")));

static u32 mmio_read(u32 offset)
{
    return *(volatile const u32 *)(MMIO_BASE + offset);
}

static void mmio_write(u32 offset, u32 value)
{
    *(volatile u32 *)(MMIO_BASE + offset) = value;
}

/* ---------------- VGA character output ---------------- */

static size_t cursor_row;
static size_t cursor_column;

static void screen_clear(void)
{
    volatile u8 *text = (volatile u8 *)VGA_TEXT_BASE;
    size_t index;

    for (index = 0u; index < VGA_COLS * VGA_ROWS; ++index)
        text[index] = (u8)' ';
    cursor_row = 0u;
    cursor_column = 0u;
}

static bool console_putc(char character)
{
    volatile u8 *text = (volatile u8 *)VGA_TEXT_BASE;

    if (character == '\r') {
        cursor_column = 0u;
        return true;
    }
    if (character == '\n') {
        if (cursor_row + 1u >= VGA_ROWS)
            return false;
        ++cursor_row;
        cursor_column = 0u;
        return true;
    }
    if (character == '\b' || character == (char)0x7f) {
        if (cursor_column > 0u)
            --cursor_column;
        else if (cursor_row > 0u) {
            --cursor_row;
            cursor_column = VGA_COLS - 1u;
        }
        text[cursor_row * VGA_COLS + cursor_column] = (u8)' ';
        return true;
    }
    text[cursor_row * VGA_COLS + cursor_column] = (u8)character;
    if (++cursor_column == VGA_COLS) {
        cursor_column = 0u;
        if (cursor_row + 1u < VGA_ROWS)
            ++cursor_row;
    }
    return true;
}

/* This program needs literal text, %s, and %%, so that is the full formatter. */
static int frog_vprintf(const char *format, va_list arguments)
{
    int count = 0;

    while (*format != '\0') {
        if (format[0] == '%' && format[1] == 's') {
            const char *text = va_arg(arguments, const char *);
            if (text == NULL)
                return -1;
            while (*text != '\0') {
                if (!console_putc(*text++))
                    return -1;
                ++count;
            }
            format += 2;
        } else if (format[0] == '%' && format[1] == '%') {
            if (!console_putc('%'))
                return -1;
            format += 2;
            ++count;
        } else {
            if (!console_putc(*format++))
                return -1;
            ++count;
        }
    }
    return count;
}

static int frog_printf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vprintf(format, arguments);
    va_end(arguments);
    return result;
}

/* ---------------- Hardware FIFO adapters ---------------- */

static int ps2_poll(u8 *scan_code)
{
    u32 status = mmio_read(PS2_STATUS);
    u32 data;

    if ((status & PS2_ERROR) != 0u)
        return SCANCODE_ERROR;
    if ((status & PS2_VALID) == 0u)
        return SCANCODE_EMPTY;
    data = mmio_read(PS2_DATA); /* Pops one physical PS/2 FIFO entry. */
    if ((data & (PS2_DATA_PARITY | PS2_DATA_FRAME)) != 0u)
        return SCANCODE_ERROR;
    *scan_code = (u8)data;
    return SCANCODE_BYTE;
}

static int uart_poll(u8 *scan_code)
{
    u32 status = mmio_read(UART_STATUS);

    if ((status & UART_READY) != 0u) {
        *scan_code = (u8)mmio_read(UART_RX_DATA); /* Pops UART input FIFO. */
        return SCANCODE_BYTE;
    }
    return (status & UART_OVERFLOW) != 0u ?
           SCANCODE_ERROR : SCANCODE_EMPTY;
}

static void recover_source(u32 source)
{
    if (source == SOURCE_PS2) {
        mmio_write(PS2_CONTROL, PS2_ENABLE | PS2_CLEAR_FIFO);
        mmio_write(PS2_CONTROL, PS2_ENABLE | PS2_CLEAR_ERRORS);
    } else {
        mmio_write(UART_CONTROL, UART_CLEAR_RX);
        mmio_write(UART_CONTROL, UART_CLEAR_ERRORS);
    }
}

/* ---------------- Set-2 decoder and source ownership ---------------- */

typedef struct {
    bool break_pending;
    bool extended_pending;
    bool left_shift;
    bool right_shift;
    bool caps_lock;
} keyboard_state_t;

typedef struct {
    bool pressed;
    char ascii;
} keyboard_event_t;

typedef struct {
    keyboard_state_t keyboard;
    u32 owner;
    u32 next_source;
} keyboard_input_t;

static keyboard_input_t keyboard_input;

static void keyboard_reset(keyboard_state_t *state)
{
    state->break_pending = false;
    state->extended_pending = false;
    state->left_shift = false;
    state->right_shift = false;
    state->caps_lock = false;
}

static bool lookup_ascii(u8 code, char *plain, char *shifted)
{
    static const u8 codes[26] = {
        0x1c, 0x32, 0x21, 0x23, 0x24, 0x2b, 0x34, 0x33, 0x43,
        0x3b, 0x42, 0x4b, 0x3a, 0x31, 0x44, 0x4d, 0x15, 0x2d,
        0x1b, 0x2c, 0x3c, 0x2a, 0x1d, 0x22, 0x35, 0x1a
    };
    size_t index;

    if (code == 0x29u) { *plain = ' '; *shifted = ' '; return true; }
    if (code == 0x5au) { *plain = '\r'; *shifted = '\r'; return true; }
    if (code == 0x66u) { *plain = '\b'; *shifted = '\b'; return true; }
    for (index = 0u; index < 26u; ++index) {
        if (codes[index] == code) {
            *plain = (char)('a' + index);
            *shifted = (char)('A' + index);
            return true;
        }
    }
    return false;
}

static int keyboard_decode(
    keyboard_state_t *state,
    u8 code,
    keyboard_event_t *event
)
{
    bool shifted_key;
    char plain;
    char shifted;

    if (code == 0xe0u) {
        if (state->extended_pending || state->break_pending)
            return DECODE_ERROR;
        state->extended_pending = true;
        return DECODE_PENDING;
    }
    if (code == 0xf0u) {
        if (state->break_pending)
            return DECODE_ERROR;
        state->break_pending = true;
        return DECODE_PENDING;
    }
    event->pressed = !state->break_pending;
    event->ascii = '\0';
    state->break_pending = false;
    if (state->extended_pending) {
        state->extended_pending = false;
        return DECODE_EVENT;
    }
    if (code == 0x12u) {
        state->left_shift = event->pressed;
        return DECODE_EVENT;
    }
    if (code == 0x59u) {
        state->right_shift = event->pressed;
        return DECODE_EVENT;
    }
    if (code == 0x58u) {
        if (event->pressed)
            state->caps_lock = !state->caps_lock;
        return DECODE_EVENT;
    }
    if (!lookup_ascii(code, &plain, &shifted))
        return DECODE_EVENT;
    shifted_key = state->left_shift || state->right_shift;
    if (event->pressed) {
        event->ascii = plain >= 'a' && plain <= 'z' ?
            (shifted_key != state->caps_lock ? shifted : plain) :
            (shifted_key ? shifted : plain);
    }
    return DECODE_EVENT;
}

static u32 other_source(u32 source)
{
    return source == SOURCE_PS2 ? SOURCE_UART : SOURCE_PS2;
}

static int poll_source(u32 source, u8 *scan_code)
{
    return source == SOURCE_PS2 ? ps2_poll(scan_code) : uart_poll(scan_code);
}

static int keyboard_poll(keyboard_event_t *event)
{
    u32 source;
    int source_result;
    int decode_result;
    u8 scan_code;

    for (;;) {
        source = keyboard_input.owner != SOURCE_NONE ?
                 keyboard_input.owner : keyboard_input.next_source;
        source_result = poll_source(source, &scan_code);
        if (source_result == SCANCODE_EMPTY &&
            keyboard_input.owner == SOURCE_NONE) {
            source = other_source(source);
            source_result = poll_source(source, &scan_code);
        }
        if (source_result == SCANCODE_EMPTY)
            return SCANCODE_EMPTY;
        if (source_result == SCANCODE_ERROR) {
            recover_source(source);
            keyboard_reset(&keyboard_input.keyboard);
            keyboard_input.owner = SOURCE_NONE;
            keyboard_input.next_source = other_source(source);
            return SCANCODE_ERROR;
        }

        decode_result = keyboard_decode(
            &keyboard_input.keyboard, scan_code, event
        );
        if (decode_result == DECODE_ERROR) {
            recover_source(source);
            keyboard_reset(&keyboard_input.keyboard);
            keyboard_input.owner = SOURCE_NONE;
            keyboard_input.next_source = other_source(source);
            return SCANCODE_ERROR;
        }
        if (decode_result == DECODE_PENDING) {
            keyboard_input.owner = source;
            continue;
        }
        keyboard_input.owner = SOURCE_NONE;
        keyboard_input.next_source = other_source(source);
        return SCANCODE_BYTE;
    }
}

static void stdio_init(void)
{
    mmio_write(PS2_CONTROL, PS2_ENABLE);
    recover_source(SOURCE_PS2);
    recover_source(SOURCE_UART);
    keyboard_reset(&keyboard_input.keyboard);
    keyboard_input.owner = SOURCE_NONE;
    keyboard_input.next_source = SOURCE_PS2;
}

static bool stdio_getc(char *character)
{
    keyboard_event_t event;

    for (;;) {
        int result = keyboard_poll(&event);
        if (result == SCANCODE_ERROR)
            return false;
        if (result == SCANCODE_BYTE && event.pressed && event.ascii != '\0') {
            *character = event.ascii;
            (void)console_putc(event.ascii == '\r' ? '\n' : event.ascii);
            return true;
        }
        /* Empty means intentional polling: there is no interrupt or task. */
    }
}

/* ---------------- Bounded line input and scan ---------------- */

typedef struct {
    char *data;
    size_t capacity;
} scan_string_t;

static int readline(char *line, size_t capacity)
{
    size_t used = 0u;
    size_t overflow = 0u;
    char character;

    for (;;) {
        if (!stdio_getc(&character)) {
            line[0] = '\0';
            return -1;
        }
        if (character == '\r' || character == '\n')
            break;
        if (character == '\b' || character == (char)0x7f) {
            if (overflow > 0u)
                --overflow;
            else if (used > 0u)
                --used;
        } else if (used + 1u < capacity) {
            line[used++] = character;
        } else {
            ++overflow;
        }
    }
    line[used] = '\0';
    return overflow == 0u ? (int)used : -1;
}

static int frog_vscanf(const char *format, va_list arguments)
{
    char line[16]; /* Editable ASCII lives here until Enter. */
    scan_string_t *destination;
    size_t format_index = 0u;
    size_t line_index = 0u;
    size_t width = 0u;
    size_t copied = 0u;

    if (format[format_index++] != '%')
        return -1;
    while (format[format_index] >= '0' && format[format_index] <= '9') {
        width = width * 10u +
                (size_t)(format[format_index++] - '0');
    }
    if (format[format_index] != 's' ||
        format[format_index + 1u] != '\0' || width == 0u)
        return -1;
    destination = va_arg(arguments, scan_string_t *);
    if (destination == NULL || destination->data == NULL ||
        width >= destination->capacity)
        return -1;
    if (readline(line, sizeof(line)) < 0)
        return -1;
    while (line[line_index] == ' ')
        ++line_index;
    while (copied < width && line[line_index] != '\0' &&
           line[line_index] != ' ') {
        destination->data[copied++] = line[line_index++];
    }
    destination->data[copied] = '\0';
    return copied == 0u ? 0 : 1;
}

static int frog_scanf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vscanf(format, arguments);
    va_end(arguments);
    return result;
}

int main(void)
{
    char name_bytes[16]; /* Successful scan stores the program value here. */
    scan_string_t name = {name_bytes, sizeof(name_bytes)};

    screen_clear();
    stdio_init();
    frog_printf("What is your name? ");
    if (frog_scanf("%15s", &name) == 1) {
        frog_printf("Hello %s!\n", name_bytes);
        frog_demo_signature = 0x48454c4fu;
    } else {
        frog_printf("Input error.\n");
        frog_demo_signature = 0xbad00001u;
    }
    return 0;
}
