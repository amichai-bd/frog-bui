#ifndef FROG_SNAKE_PLATFORM_H
#define FROG_SNAKE_PLATFORM_H
#include <frog/basic.h>
typedef struct {
    void (*init)(basic_io io, uint32_t food, uint32_t scratch);
    int (*slice)(void); /* 0: runnable, 1: frame complete, -1: interpreter error */
    int (*direction)(void);
    uint32_t (*statements)(void);
    uint32_t mode;
} snake_engine;
int snake_platform_run(snake_engine engine);
#endif
