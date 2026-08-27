#include <frog/uart.h>

#include <frog/mmio.h>

uint32_t frog_uart_status(void)
{
    return frog_mmio_read32(FROG_MMIO_STATUS_OFFSET) &
           FROG_MMIO_UART_STATUS_MASK;
}

bool frog_uart_rx_ready(void)
{
    return (frog_uart_status() & FROG_MMIO_UART_STATUS_INPUT_READY_MASK) != 0u;
}

uint8_t frog_uart_getc(void)
{
    while (!frog_uart_rx_ready()) {
    }
    return (uint8_t)(frog_mmio_read32(FROG_MMIO_RX_DATA_OFFSET) &
                     FROG_MMIO_UART_RX_DATA_MASK);
}

size_t frog_uart_getline(char *buffer, size_t capacity)
{
    size_t length = 0u;

    if (buffer == NULL || capacity == 0u) {
        return 0u;
    }

    for (;;) {
        uint8_t value = frog_uart_getc();
        if (value == (uint8_t)'\r' || value == (uint8_t)'\n') {
            break;
        }
        if (length + 1u < capacity) {
            buffer[length++] = (char)value;
        }
    }
    buffer[length] = '\0';
    return length;
}

void frog_uart_clear_rx(void)
{
    frog_mmio_write32(
        FROG_MMIO_CONTROL_OFFSET,
        FROG_MMIO_UART_CONTROL_CLEAR_RX_MASK
    );
}

void frog_uart_clear_errors(void)
{
    frog_mmio_write32(
        FROG_MMIO_CONTROL_OFFSET,
        FROG_MMIO_UART_CONTROL_CLEAR_ERRORS_MASK
    );
}
