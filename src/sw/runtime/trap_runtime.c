#include <stdint.h>

#include <frog/csr.h>

__attribute__((weak))
void frog_trap_handler(uint32_t cause, uint32_t pc, uint32_t value)
{
    (void)cause;
    (void)value;
    frog_csr_write(mepc, pc + 4u);
}
