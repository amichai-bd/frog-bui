#include <stddef.h>
#include <stdint.h>

#include <frog/mmio.h>

#define FROG_MMIO_BASIC_PASS 0x4d4d494fu

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

int main(void)
{
    static const uint8_t hex_patterns[6] = {
        0x3fu, 0x06u, 0x5bu, 0x4fu, 0x66u, 0x6du
    };
    uint32_t errors = 0u;
    size_t display;

    frog_ledr_write(0x155u);
    if (frog_ledr_read() != 0x155u) {
        ++errors;
    }

    for (display = 0u; display < 6u; ++display) {
        frog_hex_write((uint32_t)display, hex_patterns[display]);
        if (frog_hex_read((uint32_t)display) != hex_patterns[display]) {
            ++errors;
        }
    }

    frog_vga_text_color_write(0x0fu, 0x04u);
    if (frog_vga_text_color_read() != 0xf4u) {
        ++errors;
    }

    frog_demo_signature = errors == 0u ?
                          FROG_MMIO_BASIC_PASS :
                          0xbad00000u | (errors & 0x0000ffffu);
    return 0;
}
