#include <stdint.h>

#include <frog/csr.h>
#include <frog/mmio.h>

#define FROG_ILLEGAL_TRAP_PASS 0x54524150u
#define FROG_ILLEGAL_TRAP_COUNT 3u

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

volatile frog_trap_record_t frog_trap_log[FROG_ILLEGAL_TRAP_COUNT];
volatile uint32_t frog_trap_count;

void frog_trap_handler(uint32_t cause, uint32_t pc, uint32_t value)
{
    uint32_t index = frog_trap_count;

    if (index < FROG_ILLEGAL_TRAP_COUNT) {
        frog_trap_log[index].cause = cause;
        frog_trap_log[index].pc = pc;
        frog_trap_log[index].value = value;
    }
    frog_trap_count = index + 1u;
    frog_csr_write(mepc, pc + 4u);
}

static uint32_t exercise_all_csr_encodings(void)
{
    uint32_t errors = 0u;
    uint32_t old;
    uint32_t source;

    source = 0x30u;
    __asm__ volatile ("csrrw %0, mscratch, %1"
                      : "=r" (old) : "r" (source));
    errors += old != 0u;

    source = 0x05u;
    __asm__ volatile ("csrrs %0, mscratch, %1"
                      : "=r" (old) : "r" (source));
    errors += old != 0x30u;

    source = 0x10u;
    __asm__ volatile ("csrrc %0, mscratch, %1"
                      : "=r" (old) : "r" (source));
    errors += old != 0x35u;

    __asm__ volatile ("csrrwi %0, mscratch, 3" : "=r" (old));
    errors += old != 0x25u;

    __asm__ volatile ("csrrsi %0, mscratch, 4" : "=r" (old));
    errors += old != 3u;

    __asm__ volatile ("csrrci %0, mscratch, 2" : "=r" (old));
    errors += old != 7u;

    /* Both zero-source SET forms are reads and must not modify mscratch. */
    __asm__ volatile ("csrrs %0, mscratch, x0" : "=r" (old));
    errors += old != 5u;
    __asm__ volatile ("csrrsi %0, mscratch, 0" : "=r" (old));
    errors += old != 5u;
    errors += frog_csr_read(mscratch) != 5u;

    /* rd=x0 suppresses only the destination write, not the CSR update. */
    frog_csr_write(mscratch, 0u);
    errors += frog_csr_read(mscratch) != 0u;
    return errors;
}

int main(void)
{
    static const uint32_t illegal_values[FROG_ILLEGAL_TRAP_COUNT] = {
        0xffffffffu,
        0x02000033u,
        0x00000073u
    };
    uint32_t errors = 0u;
    uint32_t index;

    errors += exercise_all_csr_encodings();
    __asm__ volatile (".word 0xffffffff");
    __asm__ volatile (".word 0x02000033");
    __asm__ volatile (".word 0x00000073");

    if (frog_trap_count != FROG_ILLEGAL_TRAP_COUNT) {
        ++errors;
    }
    for (index = 0u; index < FROG_ILLEGAL_TRAP_COUNT; ++index) {
        if (frog_trap_log[index].cause != FROG_MCAUSE_ILLEGAL_INSTRUCTION) {
            ++errors;
        }
        if (frog_trap_log[index].value != illegal_values[index]) {
            ++errors;
        }
        if ((frog_trap_log[index].pc & 3u) != 0u) {
            ++errors;
        }
        if (index != 0u &&
            frog_trap_log[index].pc != frog_trap_log[index - 1u].pc + 4u) {
            ++errors;
        }
    }

    frog_ledr_write(errors == 0u ? FROG_ILLEGAL_TRAP_COUNT : 0x3ffu);
    frog_demo_signature = errors == 0u ?
                          FROG_ILLEGAL_TRAP_PASS :
                          0xbad00000u | (errors & 0x0000ffffu);
    return 0;
}
