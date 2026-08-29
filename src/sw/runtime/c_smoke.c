/* Minimal freestanding C smoke program for builder/DV flow wiring. */

#include <stdint.h>

volatile uint32_t frog_smoke_signature __attribute__((section(".frog_signature")));

uint32_t frog_mmio_api_smoke(void);
uint32_t frog_platform_api_smoke(void);
uint32_t frog_console_io_smoke(void);
uint32_t frog_stdio_smoke(void);

int main(void) {
    uint32_t platform_errors;

    (void)frog_mmio_api_smoke();
    platform_errors = frog_platform_api_smoke();
    platform_errors += frog_stdio_smoke();
    platform_errors += frog_console_io_smoke();
    frog_smoke_signature = platform_errors == 0u ?
                           0x46524f47u :
                           0xbad00000u | (platform_errors & 0x0000ffffu);
    return 0;
}
