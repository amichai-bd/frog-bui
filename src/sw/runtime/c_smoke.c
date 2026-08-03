/* Minimal freestanding C smoke program for builder/DV flow wiring. */

#include <stdint.h>

volatile uint32_t frog_smoke_signature __attribute__((section(".frog_signature")));

uint32_t frog_mmio_api_smoke(void);

int main(void) {
    (void)frog_mmio_api_smoke();
    frog_smoke_signature = 0x46524f47u;
    return 0;
}
