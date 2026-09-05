#ifndef FROG_BASIC_H
#define FROG_BASIC_H
#include <stdint.h>
#define BASIC_LINES 256
#define BASIC_ARRAY 256
typedef struct {
    void *context;
    int32_t (*key)(void *);
    int32_t (*peek)(void *, uint32_t);
    int (*poke)(void *, uint32_t, uint32_t);
    void (*draw)(void *, int32_t, int32_t, int32_t);
    void (*status)(void *, int32_t, int32_t);
    /* Emit one output line; text is borrowed for this call and is not NUL-terminated. */
    void (*print)(void *, const char *, uint32_t);
} basic_io;
typedef struct {
    int32_t vars[26], array[BASIC_ARRAY];
    const char *lines[BASIC_LINES];
    uint32_t labels[BASIC_LINES];
    uint32_t count, pc, statements, error_line;
    uint32_t wait_ms; /* WAIT request when yielded; the host owns the deadline. */
    int error, ended, yielded;
    basic_io io;
} basic_vm;
/* Source must remain alive. Load resets variables, arrays, and execution. */
int basic_load(basic_vm *vm, const char *source, basic_io io);
/* A cooperative slice: never execute more than budget BASIC statements. */
void basic_run(basic_vm *vm, uint32_t budget);
#endif
