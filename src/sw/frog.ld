/* FROG RV32I software-image layout; MEMORY is generated from cfg/memory_map.yaml. */

OUTPUT_ARCH(riscv)
ENTRY(_start)

/* BEGIN GENERATED FROG MEMORY MAP */
/* Generated from cfg/memory_map.yaml (deb9647e3588ac6ff505cfb51f8819e450070c7e548a41ab2207bb9c5db73a37); do not edit. */
MEMORY
{
    IMEM (rx) : ORIGIN = 0x00000000, LENGTH = 0x00010000 /* cfg: regions.imem */
    DMEM (rw) : ORIGIN = 0x10000000, LENGTH = 0x00010000 /* cfg: regions.dmem */
    VGA_TEXT (rw) : ORIGIN = 0x20001000, LENGTH = 0x00001000 /* cfg: regions.vga_text */
    VGA_FONT (rw) : ORIGIN = 0x20002000, LENGTH = 0x00001000 /* cfg: regions.vga_font */
}
/* END GENERATED FROG MEMORY MAP */

SECTIONS
{
    .text : ALIGN(4) {
        KEEP(*(.text.start))
        *(.text*)
        *(.rodata*)
        *(.srodata*)
    } > IMEM

    .data : ALIGN(4) {
        __data_start = .;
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
