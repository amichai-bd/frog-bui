/* FROG bootstrap reset entry for early software-image smoke tests. */

    .section .text.start, "ax"
    .global _start
    .type _start, @function

_start:
    la sp, __stack_top
    call main

.Ldone:
    j .Ldone

    .size _start, . - _start
