#include <frog/stdio.h>

volatile unsigned int frog_demo_signature
    __attribute__((section(".frog_signature")));

int main(void)
{
    char name[16];

    printf("What is your name? ");
    if (scanf("%15s", name) == 1) {
        printf("\nHello %s!\n", name);
        frog_demo_signature = 0x48454c4fu;
    } else {
        printf("\nInput error.\n");
        frog_demo_signature = 0xbad00001u;
    }
    return 0;
}
