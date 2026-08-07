#include <frog/vga_text.h>

_Static_assert(FROG_VGA_TEXT_CELL_BYTES == 1u,
               "VGA text helpers require byte-per-cell storage");
_Static_assert(FROG_VGA_TEXT_VISIBLE_BYTES <= FROG_VGA_TEXT_SIZE,
               "visible VGA text cells must fit the mapped region");

static volatile uint8_t *frog_vga_text_bytes(void)
{
    return (volatile uint8_t *)(uintptr_t)FROG_VGA_TEXT_BASE;
}

bool frog_vga_text_read(size_t row, size_t column, uint8_t *codepoint)
{
    if (row >= FROG_VGA_TEXT_ROWS || column >= FROG_VGA_TEXT_COLS ||
        codepoint == NULL) {
        return false;
    }

    *codepoint = frog_vga_text_bytes()[row * FROG_VGA_TEXT_COLS + column];
    return true;
}

bool frog_vga_text_write(size_t row, size_t column, uint8_t codepoint)
{
    if (row >= FROG_VGA_TEXT_ROWS || column >= FROG_VGA_TEXT_COLS) {
        return false;
    }

    frog_vga_text_bytes()[row * FROG_VGA_TEXT_COLS + column] = codepoint;
    return true;
}

void frog_vga_text_fill(uint8_t codepoint)
{
    volatile uint8_t *text = frog_vga_text_bytes();
    size_t index;

    for (index = 0u; index < FROG_VGA_TEXT_VISIBLE_BYTES; ++index) {
        text[index] = codepoint;
    }
}

void frog_vga_text_clear(void)
{
    frog_vga_text_fill((uint8_t)' ');
}

size_t frog_vga_text_write_string(size_t row, size_t column, const char *text)
{
    volatile uint8_t *text_memory;
    size_t index;
    size_t written = 0u;

    if (row >= FROG_VGA_TEXT_ROWS || column >= FROG_VGA_TEXT_COLS ||
        text == NULL) {
        return 0u;
    }

    text_memory = frog_vga_text_bytes();
    index = row * FROG_VGA_TEXT_COLS + column;
    while (text[written] != '\0' && index < FROG_VGA_TEXT_VISIBLE_BYTES) {
        text_memory[index++] = (uint8_t)text[written++];
    }
    return written;
}
