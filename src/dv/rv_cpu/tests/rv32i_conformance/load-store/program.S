    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
load_data:
    .word 0xff7f0180
load_half_boundaries:
    .word 0xffff8000
load_zero:
    .word 0x00000000
load_ones:
    .word 0xffffffff
store_data:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    la      t0, load_data
    lb      t1, 0(t0)
    li      t2, -128
    bne     t1, t2, fail_1
    lbu     t1, 0(t0)
    li      t2, 128
    bne     t1, t2, fail_2
    lb      t1, 3(t0)
    li      t2, -1
    bne     t1, t2, fail_3
    lb      t1, 1(t0)
    li      t2, 1
    bne     t1, t2, fail_11
    lbu     t1, 1(t0)
    li      t2, 1
    bne     t1, t2, fail_12
    lb      t1, 2(t0)
    li      t2, 127
    bne     t1, t2, fail_13
    lbu     t1, 2(t0)
    bne     t1, t2, fail_14
    lbu     t1, 3(t0)
    li      t2, 255
    bne     t1, t2, fail_15
    lh      t1, 0(t0)
    li      t2, 384
    bne     t1, t2, fail_4
    lhu     t1, 0(t0)
    li      t2, 384
    bne     t1, t2, fail_16
    lh      t1, 2(t0)
    li      t2, 0xffffff7f
    bne     t1, t2, fail_5
    lhu     t1, 2(t0)
    li      t2, 0xff7f
    bne     t1, t2, fail_6
    lw      t1, 0(t0)
    li      t2, 0xff7f0180
    bne     t1, t2, fail_7
    la      t0, store_data
    la      t0, load_half_boundaries
    lh      t1, 0(t0)
    li      t2, 0xffff8000
    bne     t1, t2, fail_17
    lhu     t1, 0(t0)
    li      t2, 0x8000
    bne     t1, t2, fail_18
    lh      t1, 2(t0)
    li      t2, -1
    bne     t1, t2, fail_19
    lhu     t1, 2(t0)
    li      t2, 0xffff
    bne     t1, t2, fail_20
    la      t0, load_zero
    lw      t1, 0(t0)
    bne     t1, zero, fail_21
    la      t0, load_ones
    lw      t1, 0(t0)
    li      t2, -1
    bne     t1, t2, fail_22
    li      t1, 0x11
    sb      t1, 0(t0)
    li      t1, 0x22
    sb      t1, 1(t0)
    li      t1, 0x33
    sb      t1, 2(t0)
    li      t1, 0x44
    sb      t1, 3(t0)
    lw      t1, 0(t0)
    li      t2, 0x44332211
    bne     t1, t2, fail_8
    li      t1, 0x5566
    sh      t1, 0(t0)
    li      t1, 0x7788
    sh      t1, 2(t0)
    lw      t1, 0(t0)
    li      t2, 0x77885566
    bne     t1, t2, fail_9
    li      t1, 0xa5a55a5a
    sw      t1, 0(t0)
    lw      t2, 0(t0)
    bne     t1, t2, fail_10
    li      a0, 0x13400006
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
fail_22: li a1, 22; call frog_fail
