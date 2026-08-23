#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/mmio.h>
#include <frog/vga_text.h>

#define FROG_WELCOME_READY 0x57454c43u
#define FROG_WELCOME_MODE_MASK 0x7u
#define FROG_WELCOME_KEY1_MASK (1u << 1)
#define FROG_WELCOME_HEX_DIGITS 6u
#define FROG_WELCOME_WORD_COUNT 6u

#define FROG_WELCOME_MODE_ROW 13u
#define FROG_WELCOME_INDEX_ROW 15u
#define FROG_WELCOME_WORD_ROW 17u
#define FROG_WELCOME_SWITCH_ROW 19u
#define FROG_WELCOME_HEX_ROW 21u
#define FROG_WELCOME_LEDR_ROW 23u
#define FROG_WELCOME_VALUE_COLUMN 12u
#define FROG_WELCOME_VALUE_WIDTH 48u

typedef struct {
    uint32_t value;
    char hex_chars[FROG_WELCOME_HEX_DIGITS];
    uint8_t decimal_points;
    const char *label;
} frog_welcome_word_t;

typedef struct {
    uint32_t switches;
    uint32_t mode;
    size_t index;
    bool key1_pressed;
} frog_welcome_state_t;

typedef struct {
    uint32_t word;
    uint32_t hex_value;
    uint32_t ledr;
    bool use_word_label;
} frog_welcome_outputs_t;

static const frog_welcome_word_t frog_welcome_words[FROG_WELCOME_WORD_COUNT] = {
    {0x4b455245u, {' ', 'K', 'E', 'R', 'E', 'N'}, 0x00u, "KEREN"},
    {0x48494c41u, {' ', ' ', 'H', 'I', 'L', 'A'}, 0x00u, "HILA"},
    {0x414d4943u, {'A', 'M', 'I', 'C', 'H', 'A'}, 0x00u, "AMICHA"},
    {0x0000f00du, {' ', ' ', 'F', '0', '0', 'd'}, 0x1cu, "F00D"},
    {0x0000beefu, {' ', ' ', 'b', 'E', 'E', 'F'}, 0x1cu, "BEEF"},
    {0x0000cafeu, {' ', ' ', 'C', 'A', 'F', 'E'}, 0x1cu, "CAFE"},
};

_Static_assert(
    sizeof(frog_welcome_words) / sizeof(frog_welcome_words[0]) ==
        FROG_WELCOME_WORD_COUNT,
    "welcome word count must match its table"
);

static const char *const frog_welcome_mode_names[8] = {
    "WORD NAME",
    "WORD HEX",
    "WORD LOW16",
    "INDEX",
    "SWITCHES",
    "LED WALK",
    "INVERT WORD",
    "WORD XOR SW",
};

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

static uint8_t frog_welcome_hex_segments(char digit)
{
    // DE10-Lite HEX pins are active-low: bits [6:0] are a..g and bit 7 is DP.
    switch (digit) {
    case '0': return 0xc0u;
    case '1': return 0xf9u;
    case '2': return 0xa4u;
    case '3': return 0xb0u;
    case '4': return 0x99u;
    case '5': return 0x92u;
    case '6': return 0x82u;
    case '7': return 0xf8u;
    case '8': return 0x80u;
    case '9': return 0x90u;
    case 'A': return 0x88u;
    case 'b': return 0x83u;
    case 'C': return 0xc6u;
    case 'd': return 0xa1u;
    case 'E': return 0x86u;
    case 'F': return 0x8eu;
    case 'H': return 0x89u;
    case 'I': return 0xf9u;
    case 'K': return 0x89u; // Closest seven-segment approximation is H.
    case 'L': return 0xc7u;
    case 'M': return 0xabu; // Closest seven-segment approximation is n.
    case 'N': return 0xabu;
    case 'R': return 0xafu; // Lowercase r is legible on seven segments.
    case '-': return 0xbfu;
    default:  return 0xffu;
    }
}

static char frog_welcome_hex_digit(uint32_t value)
{
    static const char digits[] = "0123456789ABCDEF";

    return digits[value & 0x0fu];
}

static void frog_welcome_write_field(
    size_t row,
    size_t column,
    size_t width,
    const char *text
)
{
    size_t index;

    for (index = 0u; index < width; ++index) {
        (void)frog_vga_text_write(row, column + index, (uint8_t)' ');
    }
    (void)frog_vga_text_write_string(row, column, text);
}

static void frog_welcome_write_hex32(
    size_t row,
    size_t column,
    uint32_t value
)
{
    char text[11];
    size_t digit;

    text[0] = '0';
    text[1] = 'x';
    for (digit = 0u; digit < 8u; ++digit) {
        uint32_t shift = (uint32_t)((7u - digit) * 4u);

        text[2u + digit] = frog_welcome_hex_digit(value >> shift);
    }
    text[10] = '\0';
    frog_welcome_write_field(
        row, column, FROG_WELCOME_VALUE_WIDTH, text
    );
}

static void frog_welcome_write_hex_label(const char *label)
{
    frog_welcome_write_field(
        FROG_WELCOME_HEX_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        FROG_WELCOME_VALUE_WIDTH,
        label
    );
}

static void frog_welcome_drive_hex_chars(
    const char chars[FROG_WELCOME_HEX_DIGITS],
    uint8_t decimal_points
)
{
    size_t position;

    for (position = 0u; position < FROG_WELCOME_HEX_DIGITS; ++position) {
        uint8_t segments = frog_welcome_hex_segments(chars[position]);

        if ((decimal_points & (uint8_t)(1u << position)) != 0u) {
            segments &= 0x7fu;
        }
        // Text order is HEX5..HEX0, while display index zero addresses HEX0.
        frog_hex_write(
            (uint32_t)(FROG_WELCOME_HEX_DIGITS - 1u - position),
            segments
        );
    }
}

static void frog_welcome_drive_hex_value(uint32_t value)
{
    char chars[FROG_WELCOME_HEX_DIGITS];
    size_t position;

    for (position = 0u; position < FROG_WELCOME_HEX_DIGITS; ++position) {
        uint32_t shift = (uint32_t)((FROG_WELCOME_HEX_DIGITS - 1u - position) * 4u);

        chars[position] = frog_welcome_hex_digit(value >> shift);
    }
    frog_welcome_drive_hex_chars(chars, 0u);
}

static frog_welcome_outputs_t frog_welcome_outputs(
    const frog_welcome_state_t *state
)
{
    frog_welcome_outputs_t outputs;
    uint32_t word = frog_welcome_words[state->index].value;
    uint32_t walking = 1u << state->index;

    outputs.word = word;
    outputs.hex_value = word & 0x00ffffffu;
    outputs.ledr = word & FROG_MMIO_LEDR_MASK;
    outputs.use_word_label = false;

    switch (state->mode) {
    case 0u:
        outputs.use_word_label = true;
        break;
    case 1u:
        break;
    case 2u:
        outputs.hex_value = word & 0x0000ffffu;
        outputs.ledr = outputs.hex_value & FROG_MMIO_LEDR_MASK;
        break;
    case 3u:
        outputs.hex_value = (uint32_t)state->index;
        outputs.ledr = walking;
        break;
    case 4u:
        outputs.hex_value = state->switches & FROG_MMIO_SWITCHES_MASK;
        outputs.ledr = outputs.hex_value;
        break;
    case 5u:
        outputs.hex_value = walking;
        outputs.ledr = walking;
        break;
    case 6u:
        outputs.hex_value = (~word) & 0x00ffffffu;
        outputs.ledr = outputs.hex_value & FROG_MMIO_LEDR_MASK;
        break;
    default:
        outputs.hex_value = (word ^ state->switches) & 0x00ffffffu;
        outputs.ledr = outputs.hex_value & FROG_MMIO_LEDR_MASK;
        break;
    }
    return outputs;
}

static void frog_welcome_apply_state(const frog_welcome_state_t *state)
{
    const frog_welcome_word_t *entry = &frog_welcome_words[state->index];
    frog_welcome_outputs_t outputs = frog_welcome_outputs(state);
    char mode_text[24];
    size_t mode_length = 0u;
    const char *mode_name = frog_welcome_mode_names[state->mode];

    mode_text[mode_length++] = '0';
    mode_text[mode_length++] = 'x';
    mode_text[mode_length++] = frog_welcome_hex_digit(state->mode);
    mode_text[mode_length++] = ' ';
    mode_text[mode_length++] = ' ';
    while (*mode_name != '\0' && mode_length + 1u < sizeof(mode_text)) {
        mode_text[mode_length++] = *mode_name++;
    }
    mode_text[mode_length] = '\0';

    frog_welcome_write_field(
        FROG_WELCOME_MODE_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        FROG_WELCOME_VALUE_WIDTH,
        mode_text
    );
    frog_welcome_write_hex32(
        FROG_WELCOME_INDEX_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        (uint32_t)state->index
    );
    frog_welcome_write_hex32(
        FROG_WELCOME_WORD_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        outputs.word
    );
    frog_welcome_write_hex32(
        FROG_WELCOME_SWITCH_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        state->switches
    );
    frog_welcome_write_hex32(
        FROG_WELCOME_LEDR_ROW,
        FROG_WELCOME_VALUE_COLUMN,
        outputs.ledr
    );

    if (outputs.use_word_label) {
        frog_welcome_drive_hex_chars(entry->hex_chars, entry->decimal_points);
        frog_welcome_write_hex_label(entry->label);
    } else {
        char hex_text[9];
        size_t digit;

        hex_text[0] = '0';
        hex_text[1] = 'x';
        for (digit = 0u; digit < FROG_WELCOME_HEX_DIGITS; ++digit) {
            uint32_t shift = (uint32_t)((FROG_WELCOME_HEX_DIGITS - 1u - digit) * 4u);

            hex_text[2u + digit] = frog_welcome_hex_digit(outputs.hex_value >> shift);
        }
        hex_text[8] = '\0';
        frog_welcome_drive_hex_value(outputs.hex_value);
        frog_welcome_write_hex_label(hex_text);
    }
    frog_ledr_write(outputs.ledr);
}

static void frog_welcome_initialize(frog_welcome_state_t *state)
{
    uint32_t keys;

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x00u);
    (void)frog_vga_text_write_string(2u, 20u, "KEREN AND HILA PRESENT: F.R.O.G.");
    (void)frog_vga_text_write_string(4u, 28u, "RISC-V FPGA PLATFORM");
    (void)frog_vga_text_write_string(7u, 27u, "DE10-LITE BOARD DEMO");
    (void)frog_vga_text_write_string(9u, 20u, "SW[2:0] : select display mode");
    (void)frog_vga_text_write_string(10u, 20u, "KEY1    : next word (release before next press)");
    (void)frog_vga_text_write_string(FROG_WELCOME_MODE_ROW, 3u, "mode    :");
    (void)frog_vga_text_write_string(FROG_WELCOME_INDEX_ROW, 3u, "index   :");
    (void)frog_vga_text_write_string(FROG_WELCOME_WORD_ROW, 3u, "word    :");
    (void)frog_vga_text_write_string(FROG_WELCOME_SWITCH_ROW, 3u, "switches:");
    (void)frog_vga_text_write_string(FROG_WELCOME_HEX_ROW, 3u, "HEX     :");
    (void)frog_vga_text_write_string(FROG_WELCOME_LEDR_ROW, 3u, "LEDR    :");
    (void)frog_vga_text_write_string(
        26u, 16u, "Standalone FPGA demo; UART/debug remains available."
    );

    state->switches = frog_switches_read();
    state->mode = state->switches & FROG_WELCOME_MODE_MASK;
    state->index = 0u;
    keys = frog_keys_read();
    state->key1_pressed = (keys & FROG_WELCOME_KEY1_MASK) != 0u;
    frog_welcome_apply_state(state);
    frog_demo_signature = FROG_WELCOME_READY;
}

static void frog_welcome_poll(frog_welcome_state_t *state)
{
    uint32_t switches = frog_switches_read();
    bool key1_pressed =
        (frog_keys_read() & FROG_WELCOME_KEY1_MASK) != 0u;
    bool advance = key1_pressed && !state->key1_pressed;

    state->key1_pressed = key1_pressed;
    if (advance) {
        ++state->index;
        if (state->index == FROG_WELCOME_WORD_COUNT) {
            state->index = 0u;
        }
    }
    if (!advance && switches == state->switches) {
        return;
    }
    state->switches = switches;
    state->mode = switches & FROG_WELCOME_MODE_MASK;
    frog_welcome_apply_state(state);
}

int main(void)
{
    frog_welcome_state_t state;

    frog_welcome_initialize(&state);
    for (;;) {
        frog_welcome_poll(&state);
    }
}
