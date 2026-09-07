/* Public FROG MMIO access API. */
#ifndef FROG_MMIO_H
#define FROG_MMIO_H

#include <stdint.h>

#include <frog/memory_map.h>

// Perform one volatile 32-bit read from the software-visible MMIO aperture.
static inline uint32_t frog_mmio_read32(uint32_t offset)
{
    return *(volatile const uint32_t *)(uintptr_t)(FROG_MMIO_BASE + offset);
}

// Perform one volatile 32-bit write to the software-visible MMIO aperture.
static inline void frog_mmio_write32(uint32_t offset, uint32_t value)
{
    *(volatile uint32_t *)(uintptr_t)(FROG_MMIO_BASE + offset) = value;
}

static inline void frog_ledr_write(uint32_t value)
{
    frog_mmio_write32(FROG_MMIO_LEDR_OFFSET, value & FROG_MMIO_LEDR_MASK);
}

static inline uint32_t frog_ledr_read(void)
{
    return frog_mmio_read32(FROG_MMIO_LEDR_OFFSET) & FROG_MMIO_LEDR_MASK;
}

static inline void frog_hex_write(uint32_t display, uint8_t segments)
{
    if (display < 6u) {
        frog_mmio_write32(
            FROG_MMIO_HEX0_OFFSET + (display * 4u),
            (uint32_t)segments & FROG_MMIO_HEX_MASK
        );
    }
}

static inline uint32_t frog_hex_read(uint32_t display)
{
    if (display < 6u) {
        return frog_mmio_read32(FROG_MMIO_HEX0_OFFSET + (display * 4u)) &
               FROG_MMIO_HEX_MASK;
    }
    return 0u;
}

static inline uint32_t frog_switches_read(void)
{
    return frog_mmio_read32(FROG_MMIO_SW_OFFSET) & FROG_MMIO_SWITCHES_MASK;
}

static inline uint32_t frog_keys_read(void)
{
    return frog_mmio_read32(FROG_MMIO_KEY_OFFSET) & FROG_MMIO_KEYS_MASK;
}

static inline uint32_t frog_joystick_x_read(void)
{
    return frog_mmio_read32(FROG_MMIO_JOYSTICK_X_OFFSET) &
           FROG_MMIO_JOYSTICK_X_MASK;
}

static inline uint32_t frog_joystick_y_read(void)
{
    return frog_mmio_read32(FROG_MMIO_JOYSTICK_Y_OFFSET) &
           FROG_MMIO_JOYSTICK_Y_MASK;
}

// One debounced level read: 1 while pressed, 0 while released; no side effects.
static inline uint32_t frog_joystick_button_pressed(void)
{
    return frog_mmio_read32(FROG_MMIO_JOYSTICK_STATUS_OFFSET) &
           FROG_MMIO_JOYSTICK_STATUS_MASK;
}

// Color indices use IRGB nibbles: foreground in [7:4], background in [3:0].
static inline void frog_vga_text_color_write(uint8_t foreground, uint8_t background)
{
    frog_mmio_write32(
        FROG_MMIO_VGA_TEXT_COLOR_OFFSET,
        (((uint32_t)foreground & 0x0fu) << 4) | ((uint32_t)background & 0x0fu)
    );
}

static inline uint32_t frog_vga_text_color_read(void)
{
    return frog_mmio_read32(FROG_MMIO_VGA_TEXT_COLOR_OFFSET) &
           FROG_MMIO_VGA_TEXT_COLOR_MASK;
}

static inline uint32_t frog_vga_status_read(void)
{
    return frog_mmio_read32(FROG_MMIO_VGA_STATUS_OFFSET) & FROG_MMIO_VGA_STATUS_MASK;
}

#endif /* FROG_MMIO_H */
