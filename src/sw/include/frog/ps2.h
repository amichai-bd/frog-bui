#ifndef FROG_PS2_H
#define FROG_PS2_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <frog/mmio.h>

typedef struct {
    uint8_t scan_code;
    bool parity_error;
    bool frame_error;
} frog_ps2_entry_t;

// A data read pops one valid FIFO entry. An empty read returns zero and does
// not change FIFO state.
static inline uint32_t frog_ps2_data_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_DATA_OFFSET) &
           FROG_MMIO_PS2_DATA_MASK;
}

static inline uint32_t frog_ps2_status_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_STATUS_OFFSET) &
           FROG_MMIO_PS2_STATUS_MASK;
}

static inline uint32_t frog_ps2_control_read_raw(void)
{
    return frog_mmio_read32(FROG_MMIO_PS2_CONTROL_OFFSET) &
           FROG_MMIO_PS2_CONTROL_MASK;
}

static inline void frog_ps2_control_write_raw(uint32_t value)
{
    frog_mmio_write32(
        FROG_MMIO_PS2_CONTROL_OFFSET,
        value & FROG_MMIO_PS2_CONTROL_MASK
    );
}

static inline void frog_ps2_set_enabled(bool enabled)
{
    frog_ps2_control_write_raw(
        enabled ? FROG_MMIO_PS2_CONTROL_ENABLE_MASK : 0u
    );
}

static inline void frog_ps2_clear_fifo(void)
{
    frog_ps2_control_write_raw(
        frog_ps2_control_read_raw() |
        FROG_MMIO_PS2_CONTROL_CLEAR_FIFO_MASK
    );
}

static inline void frog_ps2_clear_errors(void)
{
    frog_ps2_control_write_raw(
        frog_ps2_control_read_raw() |
        FROG_MMIO_PS2_CONTROL_CLEAR_ERRORS_MASK
    );
}

static inline uint32_t frog_ps2_fifo_count(uint32_t status)
{
    return (status & FROG_MMIO_PS2_STATUS_COUNT_MASK) >>
           FROG_MMIO_PS2_STATUS_COUNT_SHIFT;
}

static inline bool frog_ps2_try_read(frog_ps2_entry_t *entry)
{
    uint32_t data;

    if (entry == NULL ||
        (frog_ps2_status_read_raw() & FROG_MMIO_PS2_STATUS_VALID_MASK) == 0u) {
        return false;
    }

    data = frog_ps2_data_read_raw();
    entry->scan_code = (uint8_t)(data & FROG_MMIO_PS2_DATA_SCAN_CODE_MASK);
    entry->parity_error =
        (data & FROG_MMIO_PS2_DATA_PARITY_MASK) != 0u;
    entry->frame_error =
        (data & FROG_MMIO_PS2_DATA_FRAME_MASK) != 0u;
    return true;
}

// Low-level callback-compatible source. A corrupt entry is consumed and
// reported as no scan code, but this adapter cannot reset a stateful Set-2
// translator. Console users should call frog_console_input_poll_ps2 instead.
static inline bool frog_ps2_scancode_source(
    void *context,
    uint8_t *scan_code
)
{
    frog_ps2_entry_t entry;

    (void)context;
    if (scan_code == NULL || !frog_ps2_try_read(&entry) ||
        entry.parity_error || entry.frame_error) {
        return false;
    }

    *scan_code = entry.scan_code;
    return true;
}

#endif /* FROG_PS2_H */
