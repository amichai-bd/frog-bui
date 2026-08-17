    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    auipc   t0, 0
    bne     t0, zero, fail_1
    addi    zero, zero, 1
    bne     zero, zero, fail_2
    addi    t1, zero, -1
    addi    t2, t1, 1
    bne     t2, zero, fail_3
    lui     t3, 0x80000
    bge     t3, zero, fail_4
    li      a0, 0x13400001
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
