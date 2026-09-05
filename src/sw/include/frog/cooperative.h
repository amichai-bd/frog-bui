#ifndef FROG_COOPERATIVE_H
#define FROG_COOPERATIVE_H
#include <stdint.h>
typedef struct {
    void (*step)(void *);
    void *context;
    uint32_t dispatches;
} frog_task;
/* Tasks return voluntarily; callers own timing and readiness. */
void frog_cooperative_dispatch(frog_task *tasks, unsigned count);
#endif
