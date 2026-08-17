    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
fence_guard:
    .word 0x13579bdf

    .section .text
    .align 2
    .globl _start
_start:
    call    frog_install_trap_handler
    li      s0, 0x2468ace0
    /* Base implementations ignore FENCE rd/rs1 and reserved fm/masks. */
    fence   rw, rw
    .word   0x0000000f
    .word   0x0ff0000f
    .word   0xfff4040f
    /* Zifencei likewise requires funct12/rs1/rd to be ignored. */
    .word   0x0000100f
    .word   0xfff4140f
    li      t0, 0x2468ace0
    bne     s0, t0, fail_1
    la      t0, fence_guard
    lw      t1, 0(t0)
    li      t2, 0x13579bdf
    bne     t1, t2, fail_2
    la      t0, frog_trap_count
    lw      t1, 0(t0)
    bne     t1, zero, fail_3
    /* Only the six unassigned MISC-MEM funct3 values are illegal here. */
    .word   0x0000200f
    .word   0x0000300f
    .word   0x0000400f
    .word   0x0000500f
    .word   0x0000600f
    .word   0x0000700f
    la      t0, frog_trap_count
    lw      t1, 0(t0)
    li      t2, 6
    bne     t1, t2, fail_4
    la      t0, frog_trap_causes
    li      t1, 6
check_causes:
    lw      t2, 0(t0)
    li      t3, 2
    bne     t2, t3, fail_5
    addi    t0, t0, 4
    addi    t1, t1, -1
    bne     t1, zero, check_causes
    li      a0, 0x1340000a
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
fail_5: li a1, 5; call frog_fail
