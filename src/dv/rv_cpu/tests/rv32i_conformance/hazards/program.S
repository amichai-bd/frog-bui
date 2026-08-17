    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
hazard_data:
    .word 0x12345678
hazard_store:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    li      t0, 5
    addi    t1, t0, 7
    add     t2, t1, t0
    li      t3, 17
    bne     t2, t3, fail_1
    addi    t4, t2, 1
    addi    t5, zero, 0
    addi    t6, zero, 0
    add     t5, t4, zero
    li      t3, 18
    bne     t5, t3, fail_2
    la      t0, hazard_data
    lw      t1, 0(t0)
    addi    t2, t1, 1
    li      t3, 0x12345679
    bne     t2, t3, fail_3
    la      t0, hazard_store
    li      t1, 0x55667788
    sw      t1, 0(t0)
    lw      t2, 0(t0)
    bne     t1, t2, fail_4
    li      a0, 0x13400007
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
