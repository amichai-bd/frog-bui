#include <stdint.h>

#include <frog/uart.h>

#define FROG_UART_APPLICATION_INPUT_PASS 0x5541494eu
#define FROG_UART_APPLICATION_INPUT_VALUE 0xa5u
#define FROG_UART_POST_INPUT_ITERATIONS 512u

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));
volatile uint32_t frog_uart_pre_input_iterations;
volatile uint32_t frog_uart_post_input_iterations;
volatile uint32_t frog_uart_observed_input;

int main(void)
{
    uint32_t errors = 0u;
    uint32_t iteration;

    frog_uart_clear_rx();
    frog_uart_clear_errors();
    while (!frog_uart_rx_ready()) {
        ++frog_uart_pre_input_iterations;
    }

    frog_uart_observed_input = frog_uart_getc();
    if (frog_uart_observed_input != FROG_UART_APPLICATION_INPUT_VALUE) {
        ++errors;
    }
    if (frog_uart_pre_input_iterations == 0u) {
        ++errors;
    }

    for (iteration = 0u;
         iteration < FROG_UART_POST_INPUT_ITERATIONS;
         ++iteration) {
        ++frog_uart_post_input_iterations;
    }
    if (frog_uart_post_input_iterations !=
        FROG_UART_POST_INPUT_ITERATIONS) {
        ++errors;
    }

    frog_demo_signature = errors == 0u ?
                          FROG_UART_APPLICATION_INPUT_PASS :
                          0xbad00000u | (errors & 0x0000ffffu);
    return 0;
}
