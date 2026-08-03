#include <frog/mmio.h>

uint32_t frog_mmio_api_smoke(void)
{
    frog_ledr_write(0x155u);
    frog_hex_write(0u, 0x3fu);
    return frog_switches_read() ^ frog_keys_read();
}
