    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0
illegal_guard:
    .word 0xa5a55a5a

    .section .text
    .align 2
    .globl _start
_start:
    call    frog_install_trap_handler
    li      s0, 0x10203040
illegal_r_funct7:
    .word   0x203160b3
illegal_m_extension:
    .word   0x023100b3
illegal_sll_funct7:
    .word   0x403110b3
illegal_right_shift_funct7:
    .word   0x203150b3
illegal_right_shift_upper:
    .word   0x20415093
illegal_shift_upper:
    .word   0x02411093
illegal_branch_funct3:
    .word   0x00002063
illegal_branch_funct3_011:
    .word   0x00003063
illegal_load_funct3_011:
    .word   0x00003003
illegal_load_funct3_110:
    .word   0x00006003
illegal_load_funct3_111:
    .word   0x00007003
illegal_store_funct3_011:
    .word   0x00003023
illegal_store_funct3_100:
    .word   0x00004023
illegal_store_funct3_101:
    .word   0x00005023
illegal_store_funct3_110:
    .word   0x00006023
illegal_store_funct3_111:
    .word   0x00007023
illegal_read_only_csr_write:
    .word   0xf1101073
illegal_jalr_funct3:
    .word   0x000010e7
illegal_opcode:
    .word   0xffffffff
illegal_ecall:
    .word   0x00000073
illegal_ebreak:
    .word   0x00100073
illegal_csr_address:
    .word   0xfff01073
    li      t0, 0x10203040
    bne     s0, t0, fail_1
    la      t0, illegal_guard
    lw      t1, 0(t0)
    li      t2, 0xa5a55a5a
    bne     t1, t2, fail_2
    la      t0, frog_trap_count
    lw      t1, 0(t0)
    li      t2, 22
    bne     t1, t2, fail_3
    la      t0, frog_trap_causes
    li      t1, 22
check_causes:
    lw      t2, 0(t0)
    li      t3, 2
    bne     t2, t3, fail_4
    addi    t0, t0, 4
    addi    t1, t1, -1
    bne     t1, zero, check_causes
    li      a0, 0x13400009
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
