"""Directed RV32I smoke program for issue #15.

Emits program.hex plus a listing. Categories are arith / branch / jump /
load_store so the testbench can name the failing group in its log.

Committed under src/dv/; builder regenerates hex into workdir at run time.
"""

from __future__ import annotations

from pathlib import Path


def _i(imm: int) -> int:
    return imm & 0xFFF


def lui(rd: int, imm20: int) -> int:
    return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | 0x37


def auipc(rd: int, imm20: int) -> int:
    return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | 0x17


def addi(rd: int, rs1: int, imm: int) -> int:
    return (_i(imm) << 20) | (rs1 << 15) | (0x0 << 12) | (rd << 7) | 0x13


def xori(rd: int, rs1: int, imm: int) -> int:
    return (_i(imm) << 20) | (rs1 << 15) | (0x4 << 12) | (rd << 7) | 0x13


def ori(rd: int, rs1: int, imm: int) -> int:
    return (_i(imm) << 20) | (rs1 << 15) | (0x6 << 12) | (rd << 7) | 0x13


def andi(rd: int, rs1: int, imm: int) -> int:
    return (_i(imm) << 20) | (rs1 << 15) | (0x7 << 12) | (rd << 7) | 0x13


def slli(rd: int, rs1: int, shamt: int) -> int:
    return ((shamt & 0x1F) << 20) | (rs1 << 15) | (0x1 << 12) | (rd << 7) | 0x13


def srli(rd: int, rs1: int, shamt: int) -> int:
    return ((shamt & 0x1F) << 20) | (rs1 << 15) | (0x5 << 12) | (rd << 7) | 0x13


def srai(rd: int, rs1: int, shamt: int) -> int:
    return (0x40000000) | ((shamt & 0x1F) << 20) | (rs1 << 15) | (0x5 << 12) | (rd << 7) | 0x13


def add(rd: int, rs1: int, rs2: int) -> int:
    return (rs2 << 20) | (rs1 << 15) | (0x0 << 12) | (rd << 7) | 0x33


def sub(rd: int, rs1: int, rs2: int) -> int:
    return (0x40000000) | (rs2 << 20) | (rs1 << 15) | (0x0 << 12) | (rd << 7) | 0x33


def _branch(rs1: int, rs2: int, imm: int, funct3: int) -> int:
    imm &= 0x1FFE
    return (
        (((imm >> 12) & 1) << 31)
        | (((imm >> 5) & 0x3F) << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (funct3 << 12)
        | (((imm >> 1) & 0xF) << 8)
        | (((imm >> 11) & 1) << 7)
        | 0x63
    )


def beq(rs1, rs2, imm):
    return _branch(rs1, rs2, imm, 0b000)


def bne(rs1, rs2, imm):
    return _branch(rs1, rs2, imm, 0b001)


def blt(rs1, rs2, imm):
    return _branch(rs1, rs2, imm, 0b100)


def bge(rs1, rs2, imm):
    return _branch(rs1, rs2, imm, 0b101)


def jal(rd: int, imm: int) -> int:
    imm &= 0x1FFFFE
    return (
        (((imm >> 20) & 1) << 31)
        | (((imm >> 1) & 0x3FF) << 21)
        | (((imm >> 11) & 1) << 20)
        | (((imm >> 12) & 0xFF) << 12)
        | (rd << 7)
        | 0x6F
    )


def jalr(rd: int, rs1: int, imm: int) -> int:
    return (_i(imm) << 20) | (rs1 << 15) | (0x0 << 12) | (rd << 7) | 0x67


def lw(rd, rs1, imm):
    return (_i(imm) << 20) | (rs1 << 15) | (0b010 << 12) | (rd << 7) | 0x03


def sw(rs2, rs1, imm):
    imm12 = _i(imm)
    return (
        (((imm12 >> 5) & 0x7F) << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (0b010 << 12)
        | ((imm12 & 0x1F) << 7)
        | 0x23
    )


def lb(rd, rs1, imm):
    return (_i(imm) << 20) | (rs1 << 15) | (0b000 << 12) | (rd << 7) | 0x03


def lbu(rd, rs1, imm):
    return (_i(imm) << 20) | (rs1 << 15) | (0b100 << 12) | (rd << 7) | 0x03


# (instruction, category, listing text)
# Categories: arith | branch | jump | load_store
PROGRAM: list[tuple[int, str, str]] = [
    # --- arith ---
    (lui(1, 0x1), "arith", "lui  x1, 0x1            ; x1=0x1000"),
    (addi(1, 1, 5), "arith", "addi x1, x1, 5         ; x1=0x1005"),
    (addi(2, 0, 3), "arith", "addi x2, x0, 3         ; x2=3"),
    (add(3, 1, 2), "arith", "add  x3, x1, x2        ; x3=0x1008"),
    (sub(4, 3, 2), "arith", "sub  x4, x3, x2        ; x4=0x1005"),
    (xori(5, 4, 0x0F), "arith", "xori x5, x4, 0x0f      ; x5=0x100a"),
    (ori(6, 5, 0x01), "arith", "ori  x6, x5, 1         ; x6=0x100b"),
    (andi(7, 6, 0xFF), "arith", "andi x7, x6, 0xff      ; x7=0x000b"),
    (slli(8, 7, 4), "arith", "slli x8, x7, 4         ; x8=0x00b0"),
    (srli(9, 8, 2), "arith", "srli x9, x8, 2         ; x9=0x002c"),
    (addi(10, 0, -8), "arith", "addi x10, x0, -8       ; x10=0xfffffff8"),
    (srai(11, 10, 2), "arith", "srai x11, x10, 2       ; x11=0xfffffffe"),
    (auipc(12, 0), "arith", "auipc x12, 0           ; x12=pc=0x30"),
    # --- branch ---
    # PC 0x34: beq taken -> skip 0x38, land 0x3c
    (beq(0, 0, 8), "branch", "beq  x0, x0, +8        ; taken"),
    (0xFFFFFFFF, "branch", ".word 0xffffffff        ; FLUSHED ILLEGAL"),
    (addi(13, 0, 0x22), "branch", "addi x13, x0, 0x22     ; after taken"),
    # PC 0x40: bne not taken (x0==x0 is false for bne)
    (bne(0, 0, 8), "branch", "bne  x0, x0, +8        ; not taken"),
    (addi(14, 0, 0x33), "branch", "addi x14, x0, 0x33     ; fall-through"),
    (addi(15, 0, 1), "branch", "addi x15, x0, 1"),
    (addi(16, 0, 2), "branch", "addi x16, x0, 2"),
    # PC 0x4c: blt x15,x16 taken
    (blt(15, 16, 8), "branch", "blt  x15, x16, +8      ; taken"),
    (addi(17, 0, 0x44), "branch", "addi x17, x0, 0x44     ; FLUSHED"),
    (addi(17, 0, 0x55), "branch", "addi x17, x0, 0x55"),
    # PC 0x58: bge x16,x15 taken
    (bge(16, 15, 8), "branch", "bge  x16, x15, +8      ; taken"),
    (addi(18, 0, 0x66), "branch", "addi x18, x0, 0x66     ; FLUSHED"),
    (addi(18, 0, 0x77), "branch", "addi x18, x0, 0x77"),
    # --- jump ---
    # PC 0x68: jal x19, +8 -> link 0x6c, target 0x70; 0x6c flushed
    (jal(19, 8), "jump", "jal  x19, +8           ; x19=0x6c"),
    (addi(20, 0, 0x88), "jump", "addi x20, x0, 0x88     ; FLUSHED"),
    (addi(20, 0, 0x99), "jump", "addi x20, x0, 0x99"),
    # PC 0x74: prepare absolute jalr target 0x80
    (addi(22, 0, 0x80), "jump", "addi x22, x0, 0x80     ; jalr target"),
    # PC 0x78: jalr -> 0x80, link 0x7c; sequential 0x7c flushed
    (jalr(21, 22, 0), "jump", "jalr x21, 0(x22)       ; x21=0x7c"),
    (addi(23, 0, 0xAA), "jump", "addi x23, x0, 0xaa     ; FLUSHED"),
    (addi(23, 0, 0xBB), "jump", "addi x23, x0, 0xbb     ; jalr target"),
    # --- load_store ---
    (lui(24, 0x10000), "load_store", "lui  x24, 0x10000      ; DMEM"),
    (addi(25, 0, 0x123), "load_store", "addi x25, x0, 0x123"),
    (sw(25, 24, 0), "load_store", "sw   x25, 0(x24)"),
    (lw(26, 24, 0), "load_store", "lw   x26, 0(x24)"),
    (addi(27, 26, 1), "load_store", "addi x27, x26, 1       ; load-use"),
    (lb(28, 24, 0), "load_store", "lb   x28, 0(x24)       ; 0x23"),
    (lbu(29, 24, 1), "load_store", "lbu  x29, 1(x24)       ; 0x01"),
    (addi(30, 0, 0x55), "load_store", "addi x30, x0, 0x55     ; end marker"),
]


DRAIN_NOPS = 8


def main() -> None:
    here = Path(__file__).resolve().parent
    words = [word for word, _, _ in PROGRAM] + [addi(0, 0, 0)] * DRAIN_NOPS
    (here / "program.hex").write_text(
        "".join(f"{word:08x}\n" for word in words), encoding="utf-8"
    )
    listing = [
        f"0x{4 * index:04x}  {word:08x}  [{category:10}]  {text}"
        for index, (word, category, text) in enumerate(PROGRAM)
    ]
    (here / "program.lst").write_text("\n".join(listing) + "\n", encoding="utf-8")
    print(f"{len(PROGRAM)} instructions + {DRAIN_NOPS} drain nops -> program.hex")


if __name__ == "__main__":
    main()
