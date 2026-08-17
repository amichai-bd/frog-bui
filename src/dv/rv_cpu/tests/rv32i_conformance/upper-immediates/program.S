    .section .data
    .align 2
    .globl frog_test_signature
frog_test_signature:
    .word 0

    .section .text
    .align 2
    .globl _start
_start:
    lui     t0, 0x12345
    li      t1, 0x12345000
    bne     t0, t1, fail_1
    lui     t0, 0x80000
    li      t1, 0x80000000
    bne     t0, t1, fail_2
    lui     t0, 0
    bne     t0, zero, fail_4
    lui     zero, 0x54321
    bne     zero, zero, fail_5
auipc_zero_site:
    auipc   t0, 0
    la      t1, auipc_zero_site
    bne     t0, t1, fail_6
auipc_high_site:
    auipc   t0, 0x80000
    la      t1, auipc_high_site
    lui     t2, 0x80000
    add     t1, t1, t2
    bne     t0, t1, fail_7
    auipc   zero, 0x12345
    bne     zero, zero, fail_8
auipc_site:
    auipc   t0, 0x12345
    la      t1, auipc_site
    lui     t2, 0x12345
    add     t1, t1, t2
    bne     t0, t1, fail_3
    li      a0, 0x13400004
    call    frog_pass
fail_1: li a1, 1; call frog_fail
fail_2: li a1, 2; call frog_fail
fail_3: li a1, 3; call frog_fail
fail_4: li a1, 4; call frog_fail
fail_5: li a1, 5; call frog_fail
fail_6: li a1, 6; call frog_fail
fail_7: li a1, 7; call frog_fail
fail_8: li a1, 8; call frog_fail
