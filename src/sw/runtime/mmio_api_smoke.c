#include <frog/mmio.h>

uint32_t frog_mmio_api_smoke(void)
{
    frog_ledr_write(0x155u);
    frog_hex_write(0u, 0x3fu);
    // Echo the two public joystick reads into independent observable bytes.
    uint32_t x = frog_joystick_x_read();
    uint32_t y = frog_joystick_y_read();
    frog_hex_write(1u, (uint8_t)x);
    frog_hex_write(2u, (uint8_t)(x >> 8));
    frog_hex_write(3u, (uint8_t)y);
    frog_hex_write(4u, (uint8_t)(y >> 8));
    frog_hex_write(5u, (uint8_t)frog_joystick_button_pressed());
    frog_vga_text_color_write(0x0fu, 0x04u);
    return frog_switches_read() ^ frog_keys_read() ^ frog_vga_status_read();
}
