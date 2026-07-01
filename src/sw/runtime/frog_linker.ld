/* FROG early software-image linker contract. */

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
    .text : {
        KEEP(*(.text.start))
        *(.text*)
        *(.rodata*)
    } > IMEM

    .data : {
        *(.data*)
        *(.frog_signature)
    } > DMEM

    .bss (NOLOAD) : {
        *(.bss*)
        *(COMMON)
    } > DMEM

    .vga_text (NOLOAD) : {
        *(.vga_text*)
    } > VGA_TEXT

    .vga_font (NOLOAD) : {
        *(.vga_font*)
    } > VGA_FONT

    __stack_top = ORIGIN(DMEM) + LENGTH(DMEM);
}
