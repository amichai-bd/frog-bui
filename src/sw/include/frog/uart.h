#ifndef FROG_UART_H
#define FROG_UART_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// Packetized host input is buffered here while CPU software keeps running.
uint32_t frog_uart_status(void);
bool frog_uart_rx_ready(void);
bool frog_uart_try_getc(uint8_t *value);
uint8_t frog_uart_getc(void);
size_t frog_uart_getline(char *buffer, size_t capacity);
void frog_uart_clear_rx(void);
void frog_uart_clear_errors(void);

#endif /* FROG_UART_H */
