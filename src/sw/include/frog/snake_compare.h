#ifndef FROG_SNAKE_COMPARE_H
#define FROG_SNAKE_COMPARE_H
#include <frog/basic.h>
typedef struct {
    int32_t x[96], y[96];
    int32_t length, direction, apple_x, apple_y, food_index, phase, ticks;
    uint32_t food_address, scratch_address;
    basic_io io;
} snake_c;
void snake_c_init(snake_c *s, basic_io io, uint32_t food, uint32_t scratch);
void snake_c_step(snake_c *s);
extern const char snake_basic_source[];
/* Match the existing Snake food sequence; writable data is load/store accessible. */
extern uint8_t snake_food[16];
#endif
