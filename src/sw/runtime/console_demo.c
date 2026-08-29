#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/keyboard_input.h>
#include <frog/mmio.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>

#define FROG_CONSOLE_DEMO_PASS 0x434f4e53u
volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));


#if !defined(__riscv)
typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t index;
} frog_console_demo_source_t;

static frog_scancode_result_t frog_console_demo_read(
    void *context,
    uint8_t *scancode_byte
)
{
    frog_console_demo_source_t *source =
        (frog_console_demo_source_t *)context;

    if (source->index >= source->count) {
        return FROG_SCANCODE_EMPTY;
    }
    *scancode_byte = source->bytes[source->index++];
    return FROG_SCANCODE_BYTE;
}

static frog_scancode_result_t frog_console_demo_empty(
    void *context,
    uint8_t *scancode_byte
)
{
    (void)context;
    (void)scancode_byte;
    return FROG_SCANCODE_EMPTY;
}
#endif

int main(void)
{
#if !defined(__riscv)
    static const uint8_t scancodes[] = {
        0x58u,
        0x2bu, 0x2du, 0x44u, 0x34u, 0x29u,
        0x21u, 0x44u, 0x31u, 0x1bu, 0x44u, 0x4bu, 0x24u
    };
    frog_console_demo_source_t source = {
        scancodes,
        sizeof(scancodes) / sizeof(scancodes[0]),
        0u
    };
#endif
    static const char expected[] = "FROG CONSOLE";
    frog_keyboard_input_t keyboard_input;
    frog_keyboard_event_t event;
    char output[sizeof(expected)] = {0};
    size_t count;
    size_t index;
    uint32_t errors = 0u;

#if defined(__riscv)
    frog_ps2_set_enabled(true);
    frog_keyboard_input_init(&keyboard_input);
    frog_keyboard_input_clear(&keyboard_input);
#else
    const frog_scancode_source_config_t ps2 = {
        frog_console_demo_read, NULL, &source
    };
    const frog_scancode_source_config_t uart = {
        frog_console_demo_empty, NULL, NULL
    };

    frog_keyboard_input_init_sources(&keyboard_input, ps2, uart);
#endif
    count = 0u;
    while (count < sizeof(expected) - 1u) {
        frog_keyboard_poll_result_t result =
            frog_keyboard_input_poll(&keyboard_input, &event);
        if (result == FROG_KEYBOARD_POLL_EVENT &&
            frog_console_input_feed_event(&event, &output[count])) {
            ++count;
        }
    }
#if defined(__riscv)
    frog_ps2_set_enabled(false);
#else
    if (source.index != source.count) {
        ++errors;
    }
#endif
    output[count] = '\0';

    if (count != sizeof(expected) - 1u) {
        ++errors;
    }
    for (index = 0u; index < sizeof(expected); ++index) {
        if (output[index] != expected[index]) {
            ++errors;
        }
    }

    frog_vga_text_clear();
    frog_vga_text_color_write(0x0eu, 0x00u);
    if (frog_vga_text_write_string(0u, 0u, output) != sizeof(expected) - 1u) {
        ++errors;
    }

    frog_demo_signature = errors == 0u ?
                          FROG_CONSOLE_DEMO_PASS :
                          0xbad00000u | (errors & 0x0000ffffu);
    return 0;
}
