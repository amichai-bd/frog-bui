#include <stdint.h>

#include <frog/vga_text.h>

_Static_assert(FROG_VGA_TEXT_VISIBLE_BYTES <= FROG_VGA_TEXT_SIZE,
               "visible VGA text grid must fit the text memory window");

// A loadable word keeps .vga_text present in every software image. The MIF
// generator fills the remainder of the 4 KiB text window with zero.
const uint32_t frog_vga_text_seed
    __attribute__((section(".vga_text"), used, aligned(4))) = 0u;
