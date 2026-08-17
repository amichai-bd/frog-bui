    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    li      t0, 1
    li      t1, -1
    add     t2, t0, t1
    bne     t2, zero, fail_1
    sub     t2, zero, t1
    bne     t2, t0, fail_2
    li      t1, 31
    sll     t2, t0, t1
    lui     t3, 0x80000
    bne     t2, t3, fail_3
    li      t1, -1
    slt     t2, t1, t0
    bne     t2, t0, fail_4
    sltu    t2, t1, t0
    bne     t2, zero, fail_5
    li      t0, 0x55
    li      t1, 0xaa
    xor     t2, t0, t1
    li      t3, 0xff
    bne     t2, t3, fail_6
    lui     t0, 0x80000
    li      t1, 31
    srl     t2, t0, t1
    li      t3, 1
    bne     t2, t3, fail_7
    sra     t2, t0, t1
    li      t3, -1
    bne     t2, t3, fail_8
    li      t0, 0x50
    li      t1, 0x0f
    or      t2, t0, t1
    li      t3, 0x5f
    bne     t2, t3, fail_9
    and     t2, t0, t1
    bne     t2, zero, fail_10
    add     zero, t0, t1
    bne     zero, zero, fail_11
    li      t0, 0x7fffffff
    li      t1, 1
    add     t2, t0, t1
    lui     t3, 0x80000
    bne     t2, t3, fail_12
    sub     t2, t3, t3
    bne     t2, zero, fail_13
    slt     t2, t3, t0
    bne     t2, t1, fail_14
    slt     t2, t0, t3
    bne     t2, zero, fail_15
    sltu    t2, t3, t0
    bne     t2, zero, fail_16
    sltu    t2, t0, t3
    bne     t2, t1, fail_17
    li      t0, 1
    li      t1, 0
    sll     t2, t0, t1
    bne     t2, t0, fail_18
    li      t1, 1
    sll     t2, t0, t1
    li      t3, 2
    bne     t2, t3, fail_19
    li      t1, 32
    sll     t2, t0, t1
    bne     t2, t0, fail_20
    li      t1, 63
    sll     t2, t0, t1
    lui     t3, 0x80000
    bne     t2, t3, fail_21
    lui     t0, 0x80000
    li      t1, 0
    srl     t2, t0, t1
    bne     t2, t0, fail_22
    li      t1, 1
    srl     t2, t0, t1
    li      t3, 0x40000000
    bne     t2, t3, fail_23
    li      t1, 32
    srl     t2, t0, t1
    bne     t2, t0, fail_24
    li      t1, 63
    srl     t2, t0, t1
    li      t3, 1
    bne     t2, t3, fail_25
    li      t1, 0
    sra     t2, t0, t1
    bne     t2, t0, fail_26
    li      t1, 1
    sra     t2, t0, t1
    li      t3, 0xc0000000
    bne     t2, t3, fail_27
    li      t1, 32
    sra     t2, t0, t1
    bne     t2, t0, fail_28
    li      t1, 63
    sra     t2, t0, t1
    li      t3, -1
    bne     t2, t3, fail_29
    li      a0, 0x13400002
    lui     t0, 0x80000
    li      t1, -1
    xor     t2, t0, t1
    li      t3, 0x7fffffff
    bne     t2, t3, fail_30
    or      t2, zero, t0
    bne     t2, t0, fail_31
    and     t2, t1, t0
    bne     t2, t0, fail_32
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
fail_22: li a1, 22; call frog_fail
fail_23: li a1, 23; call frog_fail
fail_24: li a1, 24; call frog_fail
fail_25: li a1, 25; call frog_fail
fail_26: li a1, 26; call frog_fail
fail_27: li a1, 27; call frog_fail
fail_28: li a1, 28; call frog_fail
fail_29: li a1, 29; call frog_fail
fail_30: li a1, 30; call frog_fail
fail_31: li a1, 31; call frog_fail
fail_32: li a1, 32; call frog_fail
fail_11: li a1, 11; call frog_fail
