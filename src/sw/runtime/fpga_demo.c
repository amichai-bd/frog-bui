#include <stdint.h>

#include <frog/mmio.h>
#include <frog/vga_text.h>

#define FROG_FPGA_DEMO_READY 0x46504741u

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

static uint8_t frog_fpga_demo_segments(uint32_t value)
{
    static const uint8_t digits[16] = {
        0x3fu, 0x06u, 0x5bu, 0x4fu,
        0x66u, 0x6du, 0x7du, 0x07u,
        0x7fu, 0x6fu, 0x77u, 0x7cu,
        0x39u, 0x5eu, 0x79u, 0x71u
    };

    return digits[value & 0x0fu];
}

static uint8_t frog_fpga_demo_hex_character(uint32_t value)
{
    value &= 0x0fu;
    return (uint8_t)(value < 10u ?
                     (uint32_t)'0' + value :
                     (uint32_t)'A' + value - 10u);
}

static void frog_fpga_demo_initialize(void)
{
    frog_vga_text_clear();
    frog_vga_text_color_write(0x0fu, 0x00u);
    (void)frog_vga_text_write_string(0u, 0u, "HILA AND KEREN PRESENT: FROG ");
    (void)frog_vga_text_write_string(2u, 0u, "SW=000 KEY=0");
    frog_demo_signature = FROG_FPGA_DEMO_READY;
}

static void frog_fpga_demo_step(void)
{
    uint32_t keys;
    uint32_t switches;

    switches = frog_switches_read();
    keys = frog_keys_read();
    frog_ledr_write(switches);
    frog_hex_write(0u, frog_fpga_demo_segments(switches));
    frog_hex_write(1u, frog_fpga_demo_segments(switches >> 4));
    frog_hex_write(2u, frog_fpga_demo_segments(switches >> 8));
    frog_hex_write(5u, frog_fpga_demo_segments(keys));
    (void)frog_vga_text_write(
        2u, 3u, frog_fpga_demo_hex_character(switches >> 8)
    );
    (void)frog_vga_text_write(
        2u, 4u, frog_fpga_demo_hex_character(switches >> 4)
    );
    (void)frog_vga_text_write(
        2u, 5u, frog_fpga_demo_hex_character(switches)
    );
    (void)frog_vga_text_write(
        2u, 11u, frog_fpga_demo_hex_character(keys)
    );
}

int main(void)
{
    frog_fpga_demo_initialize();

    for (;;) {
        frog_fpga_demo_step();
    }
}
