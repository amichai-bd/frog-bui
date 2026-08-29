/*
 * Deliberately self-contained teaching version: no C headers and no FROG
 * headers. crt0.S still initializes SP/BSS and calls main; frog.ld still owns
 * the memory layout.
 *
 * What hardware does before this software sees a byte:
 *
 *   1. Two flip-flops synchronize the asynchronous PS/2 clock and data pins
 *      into the SoC clock domain (CDC protection).
 *   2. On synchronized PS/2-clock falling edges, the receiver serially
 *      collects start, 8 LSB-first data bits, odd parity, and stop.
 *   3. That serial-to-parallel register becomes one 8-bit Set-2 scan code.
 *      Start/parity/stop checks become error bits beside that byte.
 *   4. Hardware pushes {frame_error, parity_error, scan_code} into its
 *      eight-entry FIFO. If full, it drops the newest entry and sets sticky
 *      overflow. Reading PS2_DATA through MMIO pops the oldest FIFO entry.
 *
 * Software below begins at PS2_STATUS/PS2_DATA. It polls the hardware FIFO,
 * translates Set-2 bytes to characters, builds a line, scans a name, and
 * writes text into VGA character memory.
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

#define MMIO_BASE       0x20000000u
#define VGA_TEXT_BASE   0x20001000u
#define PS2_DATA        0x4cu
#define PS2_STATUS      0x50u
#define PS2_CONTROL     0x54u
#define PS2_VALID       0x001u
#define PS2_OVERFLOW    0x080u
#define PS2_DATA_PARITY 0x100u
#define PS2_DATA_FRAME  0x200u
#define PS2_ENABLE      0x1u
#define PS2_CLEAR_FIFO  0x2u
#define PS2_CLEAR_ERROR 0x4u
#define VGA_COLS        80u
#define VGA_ROWS        30u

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

/* ---------------- VGA output and tiny printf ---------------- */

static size_t cursor_row;
static size_t cursor_column;

static void screen_clear(void)
{
    volatile u8 *text = (volatile u8 *)VGA_TEXT_BASE;
    size_t index;

    for (index = 0u; index < VGA_COLS * VGA_ROWS; ++index) {
        text[index] = (u8)' ';
    }
    cursor_row = 0u;
    cursor_column = 0u;
}

static void console_putc(char character)
{
    volatile u8 *text = (volatile u8 *)VGA_TEXT_BASE;

    if (character == '\n') {
        if (cursor_row + 1u < VGA_ROWS) {
            ++cursor_row;
        }
        cursor_column = 0u;
        return;
    }
    if (character == '\r') {
        cursor_column = 0u;
        return;
    }
    text[cursor_row * VGA_COLS + cursor_column] = (u8)character;
    if (++cursor_column == VGA_COLS) {
        cursor_column = 0u;
        if (cursor_row + 1u < VGA_ROWS) {
            ++cursor_row;
        }
    }
}

static void console_write(const char *text)
{
    while (*text != '\0') {
        console_putc(*text++);
    }
}

/* This example needs literal text and %s, so that is the complete formatter. */
static int printf(const char *format, ...)
{
    va_list arguments;
    int count = 0;

    va_start(arguments, format);
    while (*format != '\0') {
        if (format[0] == '%' && format[1] == 's') {
            const char *text = va_arg(arguments, const char *);
            while (*text != '\0') {
                console_putc(*text++);
                ++count;
            }
            format += 2;
        } else {
            console_putc(*format++);
            ++count;
        }
    }
    va_end(arguments);
    return count;
}

/* ---------------- Raw PS/2 MMIO transport ---------------- */

typedef struct {
    u8 scan_code;
    bool parity_error;
    bool frame_error;
} ps2_entry_t;

static bool ps2_try_read(ps2_entry_t *entry)
{
    u32 data;

    if ((mmio_read(PS2_STATUS) & PS2_VALID) == 0u) {
        return false;
    }
    data = mmio_read(PS2_DATA); /* Accepted read pops one hardware FIFO entry. */
    entry->scan_code = (u8)data;
    entry->parity_error = (data & PS2_DATA_PARITY) != 0u;
    entry->frame_error = (data & PS2_DATA_FRAME) != 0u;
    return true;
}

/* ---------------- Set-2 keyboard translation ---------------- */

typedef struct {
    bool break_pending;
    bool extended_pending;
    bool left_shift;
    bool right_shift;
    bool caps_lock;
} keyboard_state_t;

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

static bool keyboard_feed(
    keyboard_state_t *state,
    u8 code,
    char *character
)
{
    bool pressed;
    bool shifted_key;
    char plain;
    char shifted;

    if (code == 0xe0u) { state->extended_pending = true; return false; }
    if (code == 0xf0u) { state->break_pending = true; return false; }
    pressed = !state->break_pending;
    state->break_pending = false;
    if (state->extended_pending) {
        state->extended_pending = false;
        return false;
    }
    if (code == 0x12u) { state->left_shift = pressed; return false; }
    if (code == 0x59u) { state->right_shift = pressed; return false; }
    if (code == 0x58u) {
        if (pressed) { state->caps_lock = !state->caps_lock; }
        return false;
    }
    if (!pressed || !lookup_ascii(code, &plain, &shifted)) {
        return false;
    }
    shifted_key = state->left_shift || state->right_shift;
    if (plain >= 'a' && plain <= 'z') {
        *character = shifted_key != state->caps_lock ? shifted : plain;
    } else {
        *character = shifted_key ? shifted : plain;
    }
    return true;
}

/* ---------------- Polling input session and character stream ---------------- */

typedef struct {
    keyboard_state_t keyboard;
    bool active;
    bool discarding;
    bool overflow_observed;
} ps2_session_t;

static ps2_session_t input_session;

static void ps2_begin(ps2_session_t *session)
{
    mmio_write(PS2_CONTROL, 0u);
    mmio_write(PS2_CONTROL, PS2_CLEAR_FIFO);
    mmio_write(PS2_CONTROL, PS2_CLEAR_ERROR);
    keyboard_reset(&session->keyboard);
    session->discarding = false;
    session->overflow_observed = false;
    session->active = true;
    mmio_write(PS2_CONTROL, PS2_ENABLE);
}

static void ps2_end(ps2_session_t *session)
{
    mmio_write(PS2_CONTROL, 0u);
    session->active = false;
}

static bool ps2_getc(ps2_session_t *session, char *character)
{
    for (;;) {
        ps2_entry_t entry;
        u32 status;
        char translated;

        if (!session->active ||
            (mmio_read(PS2_CONTROL) & PS2_ENABLE) == 0u) {
            return false;
        }
        status = mmio_read(PS2_STATUS);
        if ((status & PS2_OVERFLOW) != 0u &&
            !session->overflow_observed) {
            session->overflow_observed = true;
            session->discarding = true;
            keyboard_reset(&session->keyboard);
        }
        if (!ps2_try_read(&entry)) {
            continue; /* Intentional polling: no interrupt or scheduler. */
        }
        if (entry.parity_error || entry.frame_error) {
            session->discarding = true;
            keyboard_reset(&session->keyboard);
            continue;
        }
        if (!keyboard_feed(&session->keyboard, entry.scan_code, &translated)) {
            continue;
        }
        if (session->discarding) {
            if (translated == '\r') {
                return false; /* The complete damaged line is rejected. */
            }
            continue;
        }
        *character = translated;
        return true;
    }
}

/* ---------------- Line discipline and tiny scanf ---------------- */

static int readline(char *line, size_t capacity)
{
    size_t used = 0u;
    char character;

    for (;;) {
        if (!ps2_getc(&input_session, &character)) {
            line[0] = '\0';
            return -1;
        }
        if (character == '\r' || character == '\n') {
            line[used] = '\0';
            return (int)used;
        }
        if (character == '\b') {
            if (used != 0u) { --used; }
        } else if (used + 1u < capacity) {
            line[used++] = character;
        }
    }
}

static int scanf(const char *format, ...)
{
    char line[16];
    char *destination;
    size_t index = 0u;
    size_t line_start = 0u;
    size_t width = 0u;
    va_list arguments;

    /* Parse the one format used here: one width-bounded %s. */
    if (format[index++] != '%') { return -1; }
    while (format[index] >= '0' && format[index] <= '9') {
        width = width * 10u + (size_t)(format[index++] - '0');
    }
    if (format[index] != 's' || format[index + 1u] != '\0' ||
        width == 0u || width >= sizeof(line)) {
        return -1;
    }
    va_start(arguments, format);
    destination = va_arg(arguments, char *);
    va_end(arguments);

    ps2_begin(&input_session);
    if (readline(line, sizeof(line)) < 0) {
        ps2_end(&input_session);
        return -1;
    }
    ps2_end(&input_session);
    while (line[line_start] == ' ') { ++line_start; }
    index = 0u;
    while (index < width && line[line_start + index] != '\0' &&
           line[line_start + index] != ' ') {
        destination[index] = line[line_start + index];
        ++index;
    }
    destination[index] = '\0';
    return index == 0u ? 0 : 1;
}

int main(void)
{
    char name[16];

    screen_clear();
    keyboard_reset(&input_session.keyboard);
    console_write("What is your name? ");
    if (scanf("%15s", name) == 1) {
        printf("\nHello %s!\n", name);
        frog_demo_signature = 0x48454c4fu;
    } else {
        console_write("\nInput error.\n");
        frog_demo_signature = 0xbad00001u;
    }
    return 0;
}
