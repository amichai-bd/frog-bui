#include <stdint.h>

#define FROG_FIBONACCI_DONE 0x4649424fu

typedef struct {
    uint32_t fifth;
    uint32_t sixth;
    uint32_t done;
} frog_fibonacci_result_t;

/* Kept at the start of DMEM by frog.ld so the CPU test can observe it. */
volatile frog_fibonacci_result_t frog_fibonacci_result
    __attribute__((section(".frog_fibonacci"), used)) = {0u, 0u, 0u};

/* Volatile seeds force the target CPU to execute the loop at runtime. */
static volatile uint32_t fibonacci_seed_1 = 0u;
static volatile uint32_t fibonacci_seed_2 = 1u;

int main(void)
{
    uint32_t previous = fibonacci_seed_1;
    uint32_t current = fibonacci_seed_2;
    uint32_t position;

    /* One-based positions are 0, 1, 1, 2, 3, 5. */
    for (position = 3u; position <= 6u; ++position) {
        uint32_t next = previous + current;
        previous = current;
        current = next;

        if (position == 5u) {
            frog_fibonacci_result.fifth = current;
        }
        if (position == 6u) {
            frog_fibonacci_result.sixth = current;
        }
    }

    frog_fibonacci_result.done = FROG_FIBONACCI_DONE;
    return 0;
}
