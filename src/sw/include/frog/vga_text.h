#ifndef FROG_VGA_TEXT_H
#define FROG_VGA_TEXT_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/memory_map.h>

#define FROG_VGA_TEXT_COLS          FROG_VGA_TEXT_COLUMNS
#define FROG_VGA_TEXT_VISIBLE_BYTES (FROG_VGA_TEXT_COLUMNS * FROG_VGA_TEXT_ROWS)

static inline uintptr_t frog_vga_text_cell_address(size_t row, size_t column)
{
    return (uintptr_t)FROG_VGA_TEXT_BASE +
           (row * FROG_VGA_TEXT_COLUMNS + column) * FROG_VGA_TEXT_CELL_BYTES;
}

bool frog_vga_text_read(size_t row, size_t column, uint8_t *codepoint);
bool frog_vga_text_write(size_t row, size_t column, uint8_t codepoint);

// Fill or clear visible cells; unused bytes in the canonical region are untouched.
void frog_vga_text_fill(uint8_t codepoint);
void frog_vga_text_clear(void);

// Copy row-major bytes until NUL or the final visible cell, without formatting.
size_t frog_vga_text_write_string(size_t row, size_t column, const char *text);

#endif /* FROG_VGA_TEXT_H */
