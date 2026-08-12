/* FROG RV32I reset entry. */

    .section .text.start, "ax"
    .global _start
    .type _start, @function

_start:
    la sp, __stack_top
    la t0, __bss_start
    la t1, __bss_end

.Lbss_loop:
    bgeu t0, t1, .Lmain
    sw zero, 0(t0)
    addi t0, t0, 4
    j .Lbss_loop

.Lmain:
    la t0, frog_trap_entry
    /* csrw mtvec, t0; encoded directly so plain RV32I images still build. */
    .word 0x30529073
    call main

.Lhalt:

# A weak safe default keeps every image linkable. Trap-aware images provide
# the strong assembly entry from src/sw/runtime/trap_entry.S.
    .weak frog_trap_entry
    .type frog_trap_entry, @function
frog_trap_entry:
    j frog_trap_entry
    .size frog_trap_entry, . - frog_trap_entry
    j .Lhalt

    .size _start, . - _start
