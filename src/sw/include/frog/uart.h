#ifndef FROG_UART_H
#define FROG_UART_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// SW9=1 selects this application terminal on the DE10-Lite UART pair.
uint32_t frog_uart_status(void);
bool frog_uart_active(void);
bool frog_uart_rx_ready(void);
uint8_t frog_uart_getc(void);
bool frog_uart_tx_ready(void);
void frog_uart_putc(uint8_t value);
void frog_uart_puts(const char *text);
bool frog_uart_puts_if_active(const char *text);
size_t frog_uart_getline(char *buffer, size_t capacity);
void frog_uart_clear_rx(void);
void frog_uart_clear_errors(void);

#endif /* FROG_UART_H */
