/* Public FROG machine-CSR and trap runtime API. */
#ifndef FROG_CSR_H
#define FROG_CSR_H

#include <stdint.h>

#define FROG_CSR_MVENDORID      0xf11u
#define FROG_CSR_MARCHID        0xf12u
#define FROG_CSR_MIMPID         0xf13u
#define FROG_CSR_MHARTID        0xf14u
#define FROG_CSR_MISA           0x301u
#define FROG_CSR_MTVEC          0x305u
#define FROG_CSR_MCOUNTINHIBIT  0x320u
#define FROG_CSR_MSCRATCH       0x340u
#define FROG_CSR_MEPC           0x341u
#define FROG_CSR_MCAUSE         0x342u
#define FROG_CSR_MTVAL          0x343u
#define FROG_CSR_MCYCLE         0xb00u
#define FROG_CSR_MINSTRET       0xb02u
#define FROG_CSR_MCYCLEH        0xb80u
#define FROG_CSR_MINSTRETH      0xb82u
#define FROG_CSR_CYCLE          0xc00u
#define FROG_CSR_TIME           0xc01u
#define FROG_CSR_INSTRET        0xc02u
#define FROG_CSR_CYCLEH         0xc80u
#define FROG_CSR_TIMEH          0xc81u
#define FROG_CSR_INSTRETH       0xc82u
#define FROG_CSR_LFSR           0x7c0u

#define FROG_MCAUSE_ILLEGAL_INSTRUCTION 2u
#define FROG_MCOUNTINHIBIT_CY           (1u << 0)
#define FROG_MCOUNTINHIBIT_IR           (1u << 2)

#define frog_csr_read(csr_number) \
    ({ uint32_t value; \
       __asm__ volatile ("csrr %0, " #csr_number : "=r" (value)); \
       value; })

/* Force the register encodings; immediate forms are written explicitly when
 * their exact five-bit source is part of a test or low-level routine. */
#define frog_csr_write(csr_number, value) \
    __asm__ volatile ("csrw " #csr_number ", %0" :: "r" ((uint32_t)(value)))

#define frog_csr_set(csr_number, bits) \
    __asm__ volatile ("csrs " #csr_number ", %0" :: "r" ((uint32_t)(bits)))

#define frog_csr_clear(csr_number, bits) \
    __asm__ volatile ("csrc " #csr_number ", %0" :: "r" ((uint32_t)(bits)))

typedef struct {
    uint32_t cause;
    uint32_t pc;
    uint32_t value;
} frog_trap_record_t;

/* Override this weak handler to log or handle a synchronous trap. */
void frog_trap_handler(uint32_t cause, uint32_t pc, uint32_t value);

#endif /* FROG_CSR_H */
