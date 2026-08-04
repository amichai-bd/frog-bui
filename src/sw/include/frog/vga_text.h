#ifndef FROG_VGA_TEXT_H
#define FROG_VGA_TEXT_H

#include <stddef.h>
#include <stdint.h>

#include <frog/memory_map.h>

#define FROG_VGA_TEXT_COLS          80u
#define FROG_VGA_TEXT_ROWS          30u
#define FROG_VGA_TEXT_CELL_BYTES    1u
#define FROG_VGA_TEXT_VISIBLE_BYTES (FROG_VGA_TEXT_COLS * FROG_VGA_TEXT_ROWS)

static inline uintptr_t frog_vga_text_cell_address(size_t row, size_t column)
{
    return (uintptr_t)FROG_VGA_TEXT_BASE +
           (row * FROG_VGA_TEXT_COLS + column) * FROG_VGA_TEXT_CELL_BYTES;
}

#endif /* FROG_VGA_TEXT_H */
