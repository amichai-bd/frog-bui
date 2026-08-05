#ifndef FROG_VGA_TEXT_H
#define FROG_VGA_TEXT_H

#include <stdbool.h>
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

bool frog_vga_text_read(size_t row, size_t column, uint8_t *codepoint);
bool frog_vga_text_write(size_t row, size_t column, uint8_t codepoint);

// Fill or clear the scanned 80x30 cells; unused bytes 2400..4095 are untouched.
void frog_vga_text_fill(uint8_t codepoint);
void frog_vga_text_clear(void);

// Copy row-major bytes until NUL or the final visible cell, without formatting.
size_t frog_vga_text_write_string(size_t row, size_t column, const char *text);

#endif /* FROG_VGA_TEXT_H */
