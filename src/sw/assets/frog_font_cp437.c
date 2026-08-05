#include <frog/vga_font.h>

_Static_assert(FROG_VGA_FONT_BYTES == FROG_VGA_FONT_SIZE,
               "the codepoint-indexed font must fill the font memory window");

// CP437-indexed 8x16 seed font. Printable ASCII uses an original compact 5x7
// design doubled vertically; unlisted control/extended codepoints are blank.
// Each glyph below includes its readable 5x7 source drawing: '*' is a set
// foreground pixel and '.' is a cleared background pixel. The macro centers
// these five columns in an eight-pixel row and doubles each row vertically.
#define FROG_GLYPH_5X7(CODE, R0, R1, R2, R3, R4, R5, R6) \
    [(CODE) * 16u + 0u]  = 0u,                 \
    [(CODE) * 16u + 1u]  = (uint8_t)((R0) << 2), \
    [(CODE) * 16u + 2u]  = (uint8_t)((R0) << 2), \
    [(CODE) * 16u + 3u]  = (uint8_t)((R1) << 2), \
    [(CODE) * 16u + 4u]  = (uint8_t)((R1) << 2), \
    [(CODE) * 16u + 5u]  = (uint8_t)((R2) << 2), \
    [(CODE) * 16u + 6u]  = (uint8_t)((R2) << 2), \
    [(CODE) * 16u + 7u]  = (uint8_t)((R3) << 2), \
    [(CODE) * 16u + 8u]  = (uint8_t)((R3) << 2), \
    [(CODE) * 16u + 9u]  = (uint8_t)((R4) << 2), \
    [(CODE) * 16u + 10u] = (uint8_t)((R4) << 2), \
    [(CODE) * 16u + 11u] = (uint8_t)((R5) << 2), \
    [(CODE) * 16u + 12u] = (uint8_t)((R5) << 2), \
    [(CODE) * 16u + 13u] = (uint8_t)((R6) << 2), \
    [(CODE) * 16u + 14u] = (uint8_t)((R6) << 2), \
    [(CODE) * 16u + 15u] = 0u,

const uint8_t frog_font_cp437[FROG_VGA_FONT_BYTES]
    __attribute__((section(".vga_font"), used, aligned(4))) = {
    // ASCII 0x21: exclamation mark (!)
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // .....
    // ..*..
    FROG_GLYPH_5X7(0x21, 0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04)
    // ASCII 0x22: double quote (")
    // .*.*.
    // .*.*.
    // .*.*.
    // .....
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x22, 0x0a, 0x0a, 0x0a, 0x00, 0x00, 0x00, 0x00)
    // ASCII 0x23: number sign (#)
    // .*.*.
    // *****
    // .*.*.
    // .*.*.
    // *****
    // .*.*.
    // .....
    FROG_GLYPH_5X7(0x23, 0x0a, 0x1f, 0x0a, 0x0a, 0x1f, 0x0a, 0x00)
    // ASCII 0x24: dollar sign ($)
    // ..*..
    // .****
    // *.*..
    // .***.
    // ..*.*
    // ****.
    // ..*..
    FROG_GLYPH_5X7(0x24, 0x04, 0x0f, 0x14, 0x0e, 0x05, 0x1e, 0x04)
    // ASCII 0x25: percent sign (%)
    // **..*
    // **.*.
    // ..*..
    // .*...
    // .*.**
    // *..**
    // .....
    FROG_GLYPH_5X7(0x25, 0x19, 0x1a, 0x04, 0x08, 0x0b, 0x13, 0x00)
    // ASCII 0x26: ampersand (&)
    // .**..
    // *..*.
    // *.*..
    // .*...
    // *.*.*
    // *..*.
    // .**.*
    FROG_GLYPH_5X7(0x26, 0x0c, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0d)
    // ASCII 0x27: apostrophe (')
    // ..*..
    // ..*..
    // .*...
    // .....
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x27, 0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00)
    // ASCII 0x28: left parenthesis (()
    // ...*.
    // ..*..
    // .*...
    // .*...
    // .*...
    // ..*..
    // ...*.
    FROG_GLYPH_5X7(0x28, 0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02)
    // ASCII 0x29: right parenthesis ())
    // .*...
    // ..*..
    // ...*.
    // ...*.
    // ...*.
    // ..*..
    // .*...
    FROG_GLYPH_5X7(0x29, 0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08)
    // ASCII 0x2A: asterisk (*)
    // .....
    // ..*..
    // *.*.*
    // .***.
    // *.*.*
    // ..*..
    // .....
    FROG_GLYPH_5X7(0x2a, 0x00, 0x04, 0x15, 0x0e, 0x15, 0x04, 0x00)
    // ASCII 0x2B: plus sign (+)
    // .....
    // ..*..
    // ..*..
    // *****
    // ..*..
    // ..*..
    // .....
    FROG_GLYPH_5X7(0x2b, 0x00, 0x04, 0x04, 0x1f, 0x04, 0x04, 0x00)
    // ASCII 0x2C: comma (,)
    // .....
    // .....
    // .....
    // .....
    // .....
    // ..*..
    // .*...
    FROG_GLYPH_5X7(0x2c, 0x00, 0x00, 0x00, 0x00, 0x00, 0x04, 0x08)
    // ASCII 0x2D: hyphen-minus (-)
    // .....
    // .....
    // .....
    // *****
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x2d, 0x00, 0x00, 0x00, 0x1f, 0x00, 0x00, 0x00)
    // ASCII 0x2E: period (.)
    // .....
    // .....
    // .....
    // .....
    // .....
    // .....
    // ..*..
    FROG_GLYPH_5X7(0x2e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x04)
    // ASCII 0x2F: slash (/)
    // ....*
    // ...*.
    // ..*..
    // ..*..
    // .*...
    // *....
    // .....
    FROG_GLYPH_5X7(0x2f, 0x01, 0x02, 0x04, 0x04, 0x08, 0x10, 0x00)

    // ASCII 0x30: character '0'
    // .***.
    // *...*
    // *..**
    // *.*.*
    // **..*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x30, 0x0e, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0e)
    // ASCII 0x31: character '1'
    // ..*..
    // .**..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // .***.
    FROG_GLYPH_5X7(0x31, 0x04, 0x0c, 0x04, 0x04, 0x04, 0x04, 0x0e)
    // ASCII 0x32: character '2'
    // .***.
    // *...*
    // ....*
    // ...*.
    // ..*..
    // .*...
    // *****
    FROG_GLYPH_5X7(0x32, 0x0e, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1f)
    // ASCII 0x33: character '3'
    // ****.
    // ....*
    // ....*
    // .***.
    // ....*
    // ....*
    // ****.
    FROG_GLYPH_5X7(0x33, 0x1e, 0x01, 0x01, 0x0e, 0x01, 0x01, 0x1e)
    // ASCII 0x34: character '4'
    // ...*.
    // ..**.
    // .*.*.
    // *..*.
    // *****
    // ...*.
    // ...*.
    FROG_GLYPH_5X7(0x34, 0x02, 0x06, 0x0a, 0x12, 0x1f, 0x02, 0x02)
    // ASCII 0x35: character '5'
    // *****
    // *....
    // *....
    // ****.
    // ....*
    // ....*
    // ****.
    FROG_GLYPH_5X7(0x35, 0x1f, 0x10, 0x10, 0x1e, 0x01, 0x01, 0x1e)
    // ASCII 0x36: character '6'
    // .***.
    // *....
    // *....
    // ****.
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x36, 0x0e, 0x10, 0x10, 0x1e, 0x11, 0x11, 0x0e)
    // ASCII 0x37: character '7'
    // *****
    // ....*
    // ...*.
    // ..*..
    // .*...
    // .*...
    // .*...
    FROG_GLYPH_5X7(0x37, 0x1f, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08)
    // ASCII 0x38: character '8'
    // .***.
    // *...*
    // *...*
    // .***.
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x38, 0x0e, 0x11, 0x11, 0x0e, 0x11, 0x11, 0x0e)
    // ASCII 0x39: character '9'
    // .***.
    // *...*
    // *...*
    // .****
    // ....*
    // ....*
    // .***.
    FROG_GLYPH_5X7(0x39, 0x0e, 0x11, 0x11, 0x0f, 0x01, 0x01, 0x0e)
    // ASCII 0x3A: colon (:)
    // .....
    // ..*..
    // .....
    // .....
    // ..*..
    // .....
    // .....
    FROG_GLYPH_5X7(0x3a, 0x00, 0x04, 0x00, 0x00, 0x04, 0x00, 0x00)
    // ASCII 0x3B: semicolon (;)
    // .....
    // ..*..
    // .....
    // .....
    // ..*..
    // ..*..
    // .*...
    FROG_GLYPH_5X7(0x3b, 0x00, 0x04, 0x00, 0x00, 0x04, 0x04, 0x08)
    // ASCII 0x3C: less-than sign (<)
    // ...*.
    // ..*..
    // .*...
    // *....
    // .*...
    // ..*..
    // ...*.
    FROG_GLYPH_5X7(0x3c, 0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02)
    // ASCII 0x3D: equals sign (=)
    // .....
    // *****
    // .....
    // *****
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x3d, 0x00, 0x1f, 0x00, 0x1f, 0x00, 0x00, 0x00)
    // ASCII 0x3E: greater-than sign (>)
    // .*...
    // ..*..
    // ...*.
    // ....*
    // ...*.
    // ..*..
    // .*...
    FROG_GLYPH_5X7(0x3e, 0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08)
    // ASCII 0x3F: question mark (?)
    // .***.
    // *...*
    // ....*
    // ...*.
    // ..*..
    // .....
    // ..*..
    FROG_GLYPH_5X7(0x3f, 0x0e, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04)
    // ASCII 0x40: at sign (@)
    // .***.
    // *...*
    // *.***
    // *.*.*
    // *.***
    // *....
    // .***.
    FROG_GLYPH_5X7(0x40, 0x0e, 0x11, 0x17, 0x15, 0x17, 0x10, 0x0e)

    // ASCII 0x41: character 'A'
    // .***.
    // *...*
    // *...*
    // *****
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x41, 0x0e, 0x11, 0x11, 0x1f, 0x11, 0x11, 0x11)
    // ASCII 0x42: character 'B'
    // ****.
    // *...*
    // *...*
    // ****.
    // *...*
    // *...*
    // ****.
    FROG_GLYPH_5X7(0x42, 0x1e, 0x11, 0x11, 0x1e, 0x11, 0x11, 0x1e)
    // ASCII 0x43: character 'C'
    // .***.
    // *...*
    // *....
    // *....
    // *....
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x43, 0x0e, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0e)
    // ASCII 0x44: character 'D'
    // ****.
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // ****.
    FROG_GLYPH_5X7(0x44, 0x1e, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1e)
    // ASCII 0x45: character 'E'
    // *****
    // *....
    // *....
    // ****.
    // *....
    // *....
    // *****
    FROG_GLYPH_5X7(0x45, 0x1f, 0x10, 0x10, 0x1e, 0x10, 0x10, 0x1f)
    // ASCII 0x46: character 'F'
    // *****
    // *....
    // *....
    // ****.
    // *....
    // *....
    // *....
    FROG_GLYPH_5X7(0x46, 0x1f, 0x10, 0x10, 0x1e, 0x10, 0x10, 0x10)
    // ASCII 0x47: character 'G'
    // .***.
    // *...*
    // *....
    // *.***
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x47, 0x0e, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0e)
    // ASCII 0x48: character 'H'
    // *...*
    // *...*
    // *...*
    // *****
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x48, 0x11, 0x11, 0x11, 0x1f, 0x11, 0x11, 0x11)
    // ASCII 0x49: character 'I'
    // .***.
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // .***.
    FROG_GLYPH_5X7(0x49, 0x0e, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0e)
    // ASCII 0x4A: character 'J'
    // ..***
    // ...*.
    // ...*.
    // ...*.
    // ...*.
    // *..*.
    // .**..
    FROG_GLYPH_5X7(0x4a, 0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0c)
    // ASCII 0x4B: character 'K'
    // *...*
    // *..*.
    // *.*..
    // **...
    // *.*..
    // *..*.
    // *...*
    FROG_GLYPH_5X7(0x4b, 0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11)
    // ASCII 0x4C: character 'L'
    // *....
    // *....
    // *....
    // *....
    // *....
    // *....
    // *****
    FROG_GLYPH_5X7(0x4c, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1f)
    // ASCII 0x4D: character 'M'
    // *...*
    // **.**
    // *.*.*
    // *.*.*
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x4d, 0x11, 0x1b, 0x15, 0x15, 0x11, 0x11, 0x11)
    // ASCII 0x4E: character 'N'
    // *...*
    // **..*
    // *.*.*
    // *..**
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x4e, 0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11)
    // ASCII 0x4F: character 'O'
    // .***.
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x4f, 0x0e, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0e)
    // ASCII 0x50: character 'P'
    // ****.
    // *...*
    // *...*
    // ****.
    // *....
    // *....
    // *....
    FROG_GLYPH_5X7(0x50, 0x1e, 0x11, 0x11, 0x1e, 0x10, 0x10, 0x10)
    // ASCII 0x51: character 'Q'
    // .***.
    // *...*
    // *...*
    // *...*
    // *.*.*
    // *..*.
    // .**.*
    FROG_GLYPH_5X7(0x51, 0x0e, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0d)
    // ASCII 0x52: character 'R'
    // ****.
    // *...*
    // *...*
    // ****.
    // *.*..
    // *..*.
    // *...*
    FROG_GLYPH_5X7(0x52, 0x1e, 0x11, 0x11, 0x1e, 0x14, 0x12, 0x11)
    // ASCII 0x53: character 'S'
    // .****
    // *....
    // *....
    // .***.
    // ....*
    // ....*
    // ****.
    FROG_GLYPH_5X7(0x53, 0x0f, 0x10, 0x10, 0x0e, 0x01, 0x01, 0x1e)
    // ASCII 0x54: character 'T'
    // *****
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    FROG_GLYPH_5X7(0x54, 0x1f, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04)
    // ASCII 0x55: character 'U'
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x55, 0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0e)
    // ASCII 0x56: character 'V'
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .*.*.
    // ..*..
    FROG_GLYPH_5X7(0x56, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0a, 0x04)
    // ASCII 0x57: character 'W'
    // *...*
    // *...*
    // *...*
    // *.*.*
    // *.*.*
    // *.*.*
    // .*.*.
    FROG_GLYPH_5X7(0x57, 0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0a)
    // ASCII 0x58: character 'X'
    // *...*
    // *...*
    // .*.*.
    // ..*..
    // .*.*.
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x58, 0x11, 0x11, 0x0a, 0x04, 0x0a, 0x11, 0x11)
    // ASCII 0x59: character 'Y'
    // *...*
    // *...*
    // .*.*.
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    FROG_GLYPH_5X7(0x59, 0x11, 0x11, 0x0a, 0x04, 0x04, 0x04, 0x04)
    // ASCII 0x5A: character 'Z'
    // *****
    // ....*
    // ...*.
    // ..*..
    // .*...
    // *....
    // *****
    FROG_GLYPH_5X7(0x5a, 0x1f, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1f)
    // ASCII 0x5B: left square bracket ([)
    // .***.
    // .*...
    // .*...
    // .*...
    // .*...
    // .*...
    // .***.
    FROG_GLYPH_5X7(0x5b, 0x0e, 0x08, 0x08, 0x08, 0x08, 0x08, 0x0e)
    // ASCII 0x5C: backslash (\)
    // *....
    // .*...
    // ..*..
    // ..*..
    // ...*.
    // ....*
    // .....
    FROG_GLYPH_5X7(0x5c, 0x10, 0x08, 0x04, 0x04, 0x02, 0x01, 0x00)
    // ASCII 0x5D: right square bracket (])
    // .***.
    // ...*.
    // ...*.
    // ...*.
    // ...*.
    // ...*.
    // .***.
    FROG_GLYPH_5X7(0x5d, 0x0e, 0x02, 0x02, 0x02, 0x02, 0x02, 0x0e)
    // ASCII 0x5E: caret (^)
    // ..*..
    // .*.*.
    // *...*
    // .....
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x5e, 0x04, 0x0a, 0x11, 0x00, 0x00, 0x00, 0x00)
    // ASCII 0x5F: underscore (_)
    // .....
    // .....
    // .....
    // .....
    // .....
    // .....
    // *****
    FROG_GLYPH_5X7(0x5f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1f)
    // ASCII 0x60: grave accent (`)
    // .*...
    // ..*..
    // ...*.
    // .....
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x60, 0x08, 0x04, 0x02, 0x00, 0x00, 0x00, 0x00)

    // Lowercase codepoints use the same legible seed shapes as uppercase.
    // ASCII 0x61: character 'a'
    // .***.
    // *...*
    // *...*
    // *****
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x61, 0x0e, 0x11, 0x11, 0x1f, 0x11, 0x11, 0x11)
    // ASCII 0x62: character 'b'
    // ****.
    // *...*
    // *...*
    // ****.
    // *...*
    // *...*
    // ****.
    FROG_GLYPH_5X7(0x62, 0x1e, 0x11, 0x11, 0x1e, 0x11, 0x11, 0x1e)
    // ASCII 0x63: character 'c'
    // .***.
    // *...*
    // *....
    // *....
    // *....
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x63, 0x0e, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0e)
    // ASCII 0x64: character 'd'
    // ****.
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // ****.
    FROG_GLYPH_5X7(0x64, 0x1e, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1e)
    // ASCII 0x65: character 'e'
    // *****
    // *....
    // *....
    // ****.
    // *....
    // *....
    // *****
    FROG_GLYPH_5X7(0x65, 0x1f, 0x10, 0x10, 0x1e, 0x10, 0x10, 0x1f)
    // ASCII 0x66: character 'f'
    // *****
    // *....
    // *....
    // ****.
    // *....
    // *....
    // *....
    FROG_GLYPH_5X7(0x66, 0x1f, 0x10, 0x10, 0x1e, 0x10, 0x10, 0x10)
    // ASCII 0x67: character 'g'
    // .***.
    // *...*
    // *....
    // *.***
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x67, 0x0e, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0e)
    // ASCII 0x68: character 'h'
    // *...*
    // *...*
    // *...*
    // *****
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x68, 0x11, 0x11, 0x11, 0x1f, 0x11, 0x11, 0x11)
    // ASCII 0x69: character 'i'
    // .***.
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // .***.
    FROG_GLYPH_5X7(0x69, 0x0e, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0e)
    // ASCII 0x6A: character 'j'
    // ..***
    // ...*.
    // ...*.
    // ...*.
    // ...*.
    // *..*.
    // .**..
    FROG_GLYPH_5X7(0x6a, 0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0c)
    // ASCII 0x6B: character 'k'
    // *...*
    // *..*.
    // *.*..
    // **...
    // *.*..
    // *..*.
    // *...*
    FROG_GLYPH_5X7(0x6b, 0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11)
    // ASCII 0x6C: character 'l'
    // *....
    // *....
    // *....
    // *....
    // *....
    // *....
    // *****
    FROG_GLYPH_5X7(0x6c, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1f)
    // ASCII 0x6D: character 'm'
    // *...*
    // **.**
    // *.*.*
    // *.*.*
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x6d, 0x11, 0x1b, 0x15, 0x15, 0x11, 0x11, 0x11)
    // ASCII 0x6E: character 'n'
    // *...*
    // **..*
    // *.*.*
    // *..**
    // *...*
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x6e, 0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11)
    // ASCII 0x6F: character 'o'
    // .***.
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x6f, 0x0e, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0e)
    // ASCII 0x70: character 'p'
    // ****.
    // *...*
    // *...*
    // ****.
    // *....
    // *....
    // *....
    FROG_GLYPH_5X7(0x70, 0x1e, 0x11, 0x11, 0x1e, 0x10, 0x10, 0x10)
    // ASCII 0x71: character 'q'
    // .***.
    // *...*
    // *...*
    // *...*
    // *.*.*
    // *..*.
    // .**.*
    FROG_GLYPH_5X7(0x71, 0x0e, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0d)
    // ASCII 0x72: character 'r'
    // ****.
    // *...*
    // *...*
    // ****.
    // *.*..
    // *..*.
    // *...*
    FROG_GLYPH_5X7(0x72, 0x1e, 0x11, 0x11, 0x1e, 0x14, 0x12, 0x11)
    // ASCII 0x73: character 's'
    // .****
    // *....
    // *....
    // .***.
    // ....*
    // ....*
    // ****.
    FROG_GLYPH_5X7(0x73, 0x0f, 0x10, 0x10, 0x0e, 0x01, 0x01, 0x1e)
    // ASCII 0x74: character 't'
    // *****
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    FROG_GLYPH_5X7(0x74, 0x1f, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04)
    // ASCII 0x75: character 'u'
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .***.
    FROG_GLYPH_5X7(0x75, 0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0e)
    // ASCII 0x76: character 'v'
    // *...*
    // *...*
    // *...*
    // *...*
    // *...*
    // .*.*.
    // ..*..
    FROG_GLYPH_5X7(0x76, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0a, 0x04)
    // ASCII 0x77: character 'w'
    // *...*
    // *...*
    // *...*
    // *.*.*
    // *.*.*
    // *.*.*
    // .*.*.
    FROG_GLYPH_5X7(0x77, 0x11, 0x11, 0x11, 0x15, 0x15, 0x15, 0x0a)
    // ASCII 0x78: character 'x'
    // *...*
    // *...*
    // .*.*.
    // ..*..
    // .*.*.
    // *...*
    // *...*
    FROG_GLYPH_5X7(0x78, 0x11, 0x11, 0x0a, 0x04, 0x0a, 0x11, 0x11)
    // ASCII 0x79: character 'y'
    // *...*
    // *...*
    // .*.*.
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    FROG_GLYPH_5X7(0x79, 0x11, 0x11, 0x0a, 0x04, 0x04, 0x04, 0x04)
    // ASCII 0x7A: character 'z'
    // *****
    // ....*
    // ...*.
    // ..*..
    // .*...
    // *....
    // *****
    FROG_GLYPH_5X7(0x7a, 0x1f, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1f)
    // ASCII 0x7B: left curly brace ({)
    // ...*.
    // ..*..
    // ..*..
    // .*...
    // ..*..
    // ..*..
    // ...*.
    FROG_GLYPH_5X7(0x7b, 0x02, 0x04, 0x04, 0x08, 0x04, 0x04, 0x02)
    // ASCII 0x7C: vertical bar (|)
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    // ..*..
    FROG_GLYPH_5X7(0x7c, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04)
    // ASCII 0x7D: right curly brace (})
    // .*...
    // ..*..
    // ..*..
    // ...*.
    // ..*..
    // ..*..
    // .*...
    FROG_GLYPH_5X7(0x7d, 0x08, 0x04, 0x04, 0x02, 0x04, 0x04, 0x08)
    // ASCII 0x7E: tilde (~)
    // .....
    // .....
    // .*..*
    // *.**.
    // .....
    // .....
    // .....
    FROG_GLYPH_5X7(0x7e, 0x00, 0x00, 0x09, 0x16, 0x00, 0x00, 0x00)
};

#undef FROG_GLYPH_5X7
