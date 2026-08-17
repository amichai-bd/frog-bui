    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    addi    t0, zero, 2047
    li      t1, 2047
    bne     t0, t1, fail_1
    addi    t0, zero, -2048
    li      t1, -2048
    bne     t0, t1, fail_2
    slti    t0, zero, 1
    li      t1, 1
    bne     t0, t1, fail_3
    addi    t2, zero, -1
    sltiu   t0, t2, 1
    bne     t0, zero, fail_4
    xori    t0, zero, -1
    bne     t0, t2, fail_5
    ori     t0, zero, 0x55
    li      t1, 0x55
    bne     t0, t1, fail_6
    andi    t0, t2, 0x55
    bne     t0, t1, fail_7
    addi    t0, zero, 1
    slli    t0, t0, 31
    lui     t1, 0x80000
    bne     t0, t1, fail_8
    srli    t0, t0, 31
    li      t1, 1
    bne     t0, t1, fail_9
    lui     t0, 0x80000
    srai    t0, t0, 31
    li      t1, -1
    bne     t0, t1, fail_10
    addi    zero, t1, 1
    bne     zero, zero, fail_11
    lui     t0, 0x80000
    slti    t1, t0, -1
    li      t2, 1
    bne     t1, t2, fail_12
    li      t0, 0x7fffffff
    slti    t1, t0, -1
    bne     t1, zero, fail_13
    sltiu   t1, zero, -1
    bne     t1, t2, fail_14
    li      t0, -1
    sltiu   t1, t0, -1
    bne     t1, zero, fail_15
    li      t0, 1
    slli    t1, t0, 0
    bne     t1, t0, fail_16
    slli    t1, t0, 1
    li      t2, 2
    bne     t1, t2, fail_17
    lui     t0, 0x80000
    srli    t1, t0, 0
    bne     t1, t0, fail_18
    srli    t1, t0, 1
    li      t2, 0x40000000
    bne     t1, t2, fail_19
    srai    t1, t0, 0
    bne     t1, t0, fail_20
    srai    t1, t0, 1
    li      t2, 0xc0000000
    bne     t1, t2, fail_21
    li      a0, 0x13400003
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
fail_5: li a1, 5; call frog_fail
fail_6: li a1, 6; call frog_fail
fail_7: li a1, 7; call frog_fail
fail_8: li a1, 8; call frog_fail
fail_9: li a1, 9; call frog_fail
fail_10: li a1, 10; call frog_fail
fail_11: li a1, 11; call frog_fail
fail_12: li a1, 12; call frog_fail
fail_13: li a1, 13; call frog_fail
fail_14: li a1, 14; call frog_fail
fail_15: li a1, 15; call frog_fail
fail_16: li a1, 16; call frog_fail
fail_17: li a1, 17; call frog_fail
fail_18: li a1, 18; call frog_fail
fail_19: li a1, 19; call frog_fail
fail_20: li a1, 20; call frog_fail
fail_21: li a1, 21; call frog_fail
