/* Shared trap logger and deterministic completion helpers for RV32I conformance. */

    .section .text
    .align 2

    .globl frog_pass
frog_pass:
    la      t0, frog_test_signature
    sw      a0, 0(t0)
1:
    jal     zero, 1b

    .globl frog_fail
frog_fail:
    lui     a0, 0xbad00
    or      a0, a0, a1
    la      t0, frog_test_signature
    sw      a0, 0(t0)
2:
    jal     zero, 2b

    .globl frog_install_trap_handler
frog_install_trap_handler:
    la      t0, frog_trap_handler
    csrw    mtvec, t0
    la      t0, frog_trap_count
    sw      zero, 0(t0)
    ret

    .align 2
frog_trap_handler:
    csrr    t0, mcause
    csrr    t1, mepc
    csrr    t2, mtval
    la      t3, frog_trap_count
    lw      t4, 0(t3)
    slli    t5, t4, 2
    la      t6, frog_trap_causes
    add     t6, t6, t5
    sw      t0, 0(t6)
    la      t6, frog_trap_pcs
    add     t6, t6, t5
    sw      t1, 0(t6)
    la      t6, frog_trap_values
    add     t6, t6, t5
    sw      t2, 0(t6)
    addi    t4, t4, 1
    sw      t4, 0(t3)
    addi    t1, t1, 4
    csrw    mepc, t1
    mret

    .section .data
    .align 2
    .globl frog_trap_count
frog_trap_count:
    .word 0
    .globl frog_trap_causes
frog_trap_causes:
    .space 128
    .globl frog_trap_pcs
frog_trap_pcs:
    .space 128
    .globl frog_trap_values
frog_trap_values:
    .space 128

    .section .vga_text,"aw",@progbits
    .byte 0
    .section .vga_font,"aw",@progbits
    .byte 0
