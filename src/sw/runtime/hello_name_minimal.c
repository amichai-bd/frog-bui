#include <frog/stdio.h>

#define HELLO_NAME_CAPACITY 16u
#define HELLO_NAME_PASS     0x48454c4fu

volatile unsigned int frog_demo_signature
    __attribute__((section(".frog_signature")));

int main(void)
{
    char name_bytes[HELLO_NAME_CAPACITY];
    frog_scan_string_t name = {name_bytes, sizeof(name_bytes)};

    frog_printf("What is your name? ");
    if (frog_scanf("%15s", &name) == 1) {
        frog_printf("Hello %s!\n", name_bytes);
        frog_demo_signature = HELLO_NAME_PASS;
    } else {
        frog_printf("Input error.\n");
        frog_demo_signature = 0xbad00001u;
    }
    return 0;
}
