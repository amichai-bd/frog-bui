    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
wrong_path_word:
    .word 0xa5a5a5a5

    .section .text
    .align 2
    .globl _start
_start:
    la      t0, wrong_path_word
    li      t1, 0x11223344
    beq     zero, zero, branch_target
    sw      t1, 0(t0)
    .word   0xffffffff
branch_target:
    lw      t2, 0(t0)
    li      t3, 0xa5a5a5a5
    bne     t2, t3, fail_1
    jal     zero, jump_target
    sw      t1, 0(t0)
    .word   0x00000000
jump_target:
    lw      t2, 0(t0)
    bne     t2, t3, fail_2
    la      t4, frog_trap_count
    lw      t5, 0(t4)
    bne     t5, zero, fail_3
    li      a0, 0x13400008
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
