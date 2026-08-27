#include <frog/uart.h>

#include <frog/mmio.h>

uint32_t frog_uart_status(void)
{
    return frog_mmio_read32(FROG_MMIO_STATUS_OFFSET) &
           FROG_MMIO_UART_STATUS_MASK;
}

bool frog_uart_active(void)
{
    return (frog_uart_status() & FROG_MMIO_UART_STATUS_ACTIVE_MASK) != 0u;
}

bool frog_uart_rx_ready(void)
{
    return (frog_uart_status() & FROG_MMIO_UART_STATUS_RX_READY_MASK) != 0u;
}

uint8_t frog_uart_getc(void)
{
    while (!frog_uart_rx_ready()) {
    }
    return (uint8_t)(frog_mmio_read32(FROG_MMIO_RX_DATA_OFFSET) &
                     FROG_MMIO_UART_RX_DATA_MASK);
}

bool frog_uart_tx_ready(void)
{
    return (frog_uart_status() & FROG_MMIO_UART_STATUS_TX_READY_MASK) != 0u;
}

void frog_uart_putc(uint8_t value)
{
    while (!frog_uart_tx_ready()) {
    }
    frog_mmio_write32(
        FROG_MMIO_TX_DATA_OFFSET,
        (uint32_t)value & FROG_MMIO_UART_TX_DATA_MASK
    );
}

void frog_uart_puts(const char *text)
{
    if (text == NULL) {
        return;
    }
    while (*text != '\0') {
        frog_uart_putc((uint8_t)*text);
        ++text;
    }
}

bool frog_uart_puts_if_active(const char *text)
{
    if (text == NULL) {
        return true;
    }
    while (*text != '\0') {
        uint32_t status;

        do {
            status = frog_uart_status();
            if ((status & FROG_MMIO_UART_STATUS_ACTIVE_MASK) == 0u) {
                return false;
            }
        } while ((status & FROG_MMIO_UART_STATUS_TX_READY_MASK) == 0u);
        frog_mmio_write32(
            FROG_MMIO_TX_DATA_OFFSET,
            (uint32_t)(uint8_t)*text & FROG_MMIO_UART_TX_DATA_MASK
        );
        ++text;
    }
    return true;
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
