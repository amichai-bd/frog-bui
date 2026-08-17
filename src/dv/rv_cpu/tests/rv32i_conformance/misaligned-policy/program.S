    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
misaligned_data:
    .word 0x11223344
misaligned_store_guard:
    .word 0xa5a55a5a

    .section .text
    .align 2
    .globl _start
_start:
    call    frog_install_trap_handler
    la      s2, misaligned_data
    li      s0, 0x55667788
    li      s5, 0x55667788
misaligned_lh:
    lh      s0, 1(s2)
    bne     s0, s5, fail_1
misaligned_lw_1:
    lw      s0, 1(s2)
    bne     s0, s5, fail_22
misaligned_lw:
    lw      s0, 2(s2)
    bne     s0, s5, fail_2
misaligned_lw_3:
    lw      s0, 3(s2)
    bne     s0, s5, fail_23
    la      s3, misaligned_store_guard
    li      s4, 0x01020304
misaligned_sh:
    sh      s4, 1(s3)
misaligned_sw_1:
    sw      s4, 1(s3)
misaligned_sw:
    sw      s4, 2(s3)
misaligned_sw_3:
    sw      s4, 3(s3)
    lw      t1, 0(s3)
    li      t2, 0xa5a55a5a
    bne     t1, t2, fail_3
misaligned_branch:
    .word   0x00000163
after_misaligned_branch:
    li      s1, 0x10203040
misaligned_jal:
    .word   0x002004ef
after_misaligned_jal:
    li      t0, 0x10203040
    bne     s1, t0, fail_4
    la      t0, jalr_target
    addi    t0, t0, 2
misaligned_jalr:
    jalr    s1, 0(t0)
after_misaligned_jalr:
    li      t0, 0x10203040
    bne     s1, t0, fail_5
    la      t0, frog_trap_count
    lw      t1, 0(t0)
    li      t2, 11
    bne     t1, t2, fail_6
    la      t0, frog_trap_causes
    li      t1, 4
    li      t2, 4
check_load_causes:
    lw      t3, 0(t0)
    bne     t3, t2, fail_7
    addi    t0, t0, 4
    addi    t1, t1, -1
    bne     t1, zero, check_load_causes
    li      t1, 4
    li      t2, 6
check_store_causes:
    lw      t3, 0(t0)
    bne     t3, t2, fail_7
    addi    t0, t0, 4
    addi    t1, t1, -1
    bne     t1, zero, check_store_causes
    li      t1, 3
    li      t2, 0
check_instruction_causes:
    lw      t3, 0(t0)
    bne     t3, t2, fail_7
    addi    t0, t0, 4
    addi    t1, t1, -1
    bne     t1, zero, check_instruction_causes
    la      t0, frog_trap_values
    lw      t1, 0(t0)
    addi    t2, s2, 1
    bne     t1, t2, fail_14
    lw      t1, 4(t0)
    addi    t2, s2, 1
    bne     t1, t2, fail_15
    lw      t1, 8(t0)
    addi    t2, s2, 2
    bne     t1, t2, fail_16
    lw      t1, 12(t0)
    addi    t2, s2, 3
    bne     t1, t2, fail_17
    lw      t1, 16(t0)
    addi    t2, s3, 1
    bne     t1, t2, fail_18
    lw      t1, 20(t0)
    addi    t2, s3, 1
    bne     t1, t2, fail_19
    lw      t1, 24(t0)
    addi    t2, s3, 2
    bne     t1, t2, fail_20
    lw      t1, 28(t0)
    addi    t2, s3, 3
    bne     t1, t2, fail_24
    lw      t1, 32(t0)
    la      t2, misaligned_branch
    addi    t2, t2, 2
    bne     t1, t2, fail_25
    lw      t1, 36(t0)
    la      t2, misaligned_jal
    addi    t2, t2, 2
    bne     t1, t2, fail_26
    lw      t1, 40(t0)
    la      t2, jalr_target
    addi    t2, t2, 2
    bne     t1, t2, fail_27
    li      a0, 0x1340000b
    call    frog_pass
    .align 2
jalr_target:
    jal     zero, fail_21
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
fail_22: li a1, 22; call frog_fail
fail_23: li a1, 23; call frog_fail
fail_24: li a1, 24; call frog_fail
fail_25: li a1, 25; call frog_fail
fail_26: li a1, 26; call frog_fail
fail_27: li a1, 27; call frog_fail
fail_21: li a1, 21; call frog_fail
