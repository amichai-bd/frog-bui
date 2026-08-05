#include <frog/mmio.h>

uint32_t frog_mmio_api_smoke(void)
{
    frog_ledr_write(0x155u);
    frog_hex_write(0u, 0x3fu);
    frog_vga_text_color_write(0x0fu, 0x04u);
    return frog_switches_read() ^ frog_keys_read() ^ frog_vga_status_read();
}
