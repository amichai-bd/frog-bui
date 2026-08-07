#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/mmio.h>
#include <frog/vga_text.h>

#define FROG_CONSOLE_DEMO_PASS 0x434f4e53u

typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t index;
} frog_console_demo_source_t;

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

static bool frog_console_demo_read(void *context, uint8_t *scancode_byte)
{
    frog_console_demo_source_t *source =
        (frog_console_demo_source_t *)context;

    if (source->index >= source->count) {
        return false;
    }
    *scancode_byte = source->bytes[source->index++];
    return true;
}

int main(void)
{
    static const uint8_t scancodes[] = {
        0x58u,
        0x2bu, 0x2du, 0x44u, 0x34u, 0x29u,
        0x21u, 0x44u, 0x31u, 0x1bu, 0x44u, 0x4bu, 0x24u
    };
    static const char expected[] = "FROG CONSOLE";
    frog_console_demo_source_t source = {
        scancodes,
        sizeof(scancodes) / sizeof(scancodes[0]),
        0u
    };
    frog_console_input_t console;
    char output[sizeof(expected)] = {0};
    size_t count;
    size_t index;
    uint32_t errors = 0u;

    frog_console_input_init(&console);
    count = frog_console_input_poll(
        &console,
        frog_console_demo_read,
        &source,
        output,
        sizeof(expected) - 1u
    );
    output[count] = '\0';

    if (count != sizeof(expected) - 1u || source.index != source.count) {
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
