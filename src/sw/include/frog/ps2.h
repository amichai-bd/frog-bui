#ifndef FROG_PS2_H
#define FROG_PS2_H

#include <stdbool.h>
#include <stdint.h>

#include <frog/mmio.h>

// These accessors intentionally expose raw words. Issue #27 owns the eventual
// PS/2 valid, FIFO/pop, error, and ready semantics.
static inline uint32_t frog_ps2_data_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_DATA_OFFSET);
}

static inline uint32_t frog_ps2_status_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_STATUS_OFFSET);
}

static inline uint32_t frog_ps2_control_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_CONTROL_OFFSET) &
           FROG_MMIO_PS2_CONTROL_ENABLE_MASK;
}

static inline void frog_ps2_control_write_raw(uint32_t value)
{
    frog_mmio_write32(
        FROG_MMIO_PS2_CONTROL_OFFSET,
        value & FROG_MMIO_PS2_CONTROL_ENABLE_MASK
    );
}

static inline void frog_ps2_set_enabled(bool enabled)
{
    frog_ps2_control_write_raw(
        enabled ? FROG_MMIO_PS2_CONTROL_ENABLE_MASK : 0u
    );
}

#endif /* FROG_PS2_H */
