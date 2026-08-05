/* FROG RV32I software-image layout; values mirror cfg/memory_map.yaml. */

OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    IMEM (rx)     : ORIGIN = 0x00000000, LENGTH = 0x00010000
    DMEM (rw)     : ORIGIN = 0x10000000, LENGTH = 0x00010000
    VGA_TEXT (rw) : ORIGIN = 0x20001000, LENGTH = 0x00001000
    VGA_FONT (rw) : ORIGIN = 0x20002000, LENGTH = 0x00001000
}

SECTIONS
{
    .text : ALIGN(4) {
        KEEP(*(.text.start))
        *(.text*)
        *(.rodata*)
    } > IMEM

    .data : ALIGN(4) {
        __data_start = .;
        KEEP(*(.frog_fibonacci))
        *(.data*)
        *(.sdata*)
        *(.frog_signature)
        __data_end = .;
    } > DMEM

    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*)
        *(.sbss*)
        *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > DMEM

    .vga_text : ALIGN(4) { KEEP(*(.vga_text*)) } > VGA_TEXT
    .vga_font : ALIGN(4) { KEEP(*(.vga_font*)) } > VGA_FONT

    __stack_size = 0x1000;
    __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
    __stack_bottom = __stack_top - __stack_size;
    ASSERT(__bss_end <= __stack_bottom, "DMEM data/BSS overlaps reserved stack")
}
