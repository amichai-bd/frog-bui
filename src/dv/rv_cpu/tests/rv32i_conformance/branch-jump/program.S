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
    li      t1, 1
    beq     t0, t1, beq_taken
    jal     zero, fail_1
beq_taken:
    bne     t0, t1, fail_2
    li      t1, 2
    bne     t0, t1, bne_taken
    jal     zero, fail_3
bne_taken:
    beq     t0, t1, fail_13
    li      t0, -1
    li      t1, 1
    blt     t0, t1, blt_taken
    jal     zero, fail_4
blt_taken:
    bge     t1, t0, bge_taken
    jal     zero, fail_14
bge_taken:
    bge     t0, t1, fail_5
    bltu    t0, t1, fail_6
    bgeu    t0, t1, bgeu_taken
    jal     zero, fail_7
bgeu_taken:
    bgeu    t1, t0, fail_16
    bltu    t1, t0, bltu_taken
    jal     zero, fail_15
bltu_taken:
    lui     t0, 0x80000
    li      t1, 0x7fffffff
    blt     t0, t1, signed_min_less
    jal     zero, fail_20
signed_min_less:
    bge     t1, t0, signed_max_greater
    jal     zero, fail_21
signed_max_greater:
    li      t1, 3
    li      t2, 0
loop_back:
    addi    t2, t2, 1
    blt     t2, t1, loop_back
    li      t3, 3
    bne     t2, t3, fail_8
    jal     ra, jal_target
jal_return:
    jal     zero, fail_9
jal_target:
    la      t0, jal_return
    bne     ra, t0, fail_10
    li      t4, 0
    jal     zero, jal_backward_entry
jal_backward_target:
    addi    t4, t4, 1
    jal     zero, jal_backward_done
jal_backward_entry:
    jal     zero, jal_backward_target
jal_backward_done:
    li      t5, 1
    bne     t4, t5, fail_17
    la      t0, jalr_target
    ori     t0, t0, 1
    jalr    s1, 0(t0)
jalr_return:
    jal     zero, fail_11
jalr_target:
    la      t1, jalr_return
    bne     s1, t1, fail_12
    la      t0, jalr_x0_target
    jalr    zero, 0(t0)
    jal     zero, fail_18
jalr_x0_target:
    bne     zero, zero, fail_19
    li      a0, 0x13400005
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
