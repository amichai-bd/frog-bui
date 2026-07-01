/* Minimal freestanding C smoke program for builder/DV flow wiring. */

#include <stdint.h>

volatile uint32_t frog_smoke_signature __attribute__((section(".frog_signature")));

int main(void) {
    frog_smoke_signature = 0x46524f47u;
    return 0;
}
