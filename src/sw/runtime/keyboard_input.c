#include <stddef.h>

#include <frog/keyboard_input.h>
#include <frog/ps2.h>
#include <frog/uart.h>

static frog_keyboard_source_t frog_keyboard_other_source(
    frog_keyboard_source_t source
)
{
    return source == FROG_KEYBOARD_SOURCE_PS2 ?
           FROG_KEYBOARD_SOURCE_UART : FROG_KEYBOARD_SOURCE_PS2;
}

static frog_scancode_source_config_t *frog_keyboard_source_config(
    frog_keyboard_input_t *input,
    frog_keyboard_source_t source
)
{
    return source == FROG_KEYBOARD_SOURCE_PS2 ? &input->ps2 : &input->uart;
}

static void frog_keyboard_recover_source(
    frog_keyboard_input_t *input,
    frog_keyboard_source_t source
)
{
    frog_scancode_source_config_t *config =
        frog_keyboard_source_config(input, source);

    if (config->recover != NULL) {
        config->recover(config->context);
    }
    frog_keyboard_init(&input->keyboard);
    input->owner = FROG_KEYBOARD_SOURCE_NONE;
    input->next_source = frog_keyboard_other_source(source);
}

static void frog_keyboard_reset_state(frog_keyboard_input_t *input)
{
    frog_keyboard_init(&input->keyboard);
    input->owner = FROG_KEYBOARD_SOURCE_NONE;
    input->next_source = FROG_KEYBOARD_SOURCE_PS2;
}

void frog_keyboard_input_init_sources(
    frog_keyboard_input_t *input,
    frog_scancode_source_config_t ps2,
    frog_scancode_source_config_t uart
)
{
    if (input == NULL) {
        return;
    }
    input->ps2 = ps2;
    input->uart = uart;
    frog_keyboard_reset_state(input);
}

void frog_keyboard_input_init(frog_keyboard_input_t *input)
{
    const frog_scancode_source_config_t ps2 = {
        frog_ps2_scancode_poll, frog_ps2_scancode_recover, NULL
    };
    const frog_scancode_source_config_t uart = {
        frog_uart_scancode_poll, frog_uart_scancode_recover, NULL
    };

    frog_keyboard_input_init_sources(input, ps2, uart);
}

void frog_keyboard_input_reset(frog_keyboard_input_t *input)
{
    if (input == NULL) {
        return;
    }
    if (input->owner == FROG_KEYBOARD_SOURCE_PS2 ||
        input->owner == FROG_KEYBOARD_SOURCE_UART) {
        frog_keyboard_recover_source(input, input->owner);
        return;
    }
    frog_keyboard_reset_state(input);
}

void frog_keyboard_input_clear(frog_keyboard_input_t *input)
{
    if (input == NULL) {
        return;
    }
    if (input->ps2.recover != NULL) {
        input->ps2.recover(input->ps2.context);
    }
    if (input->uart.recover != NULL) {
        input->uart.recover(input->uart.context);
    }
    frog_keyboard_reset_state(input);
}

frog_keyboard_poll_result_t frog_keyboard_input_poll(
    frog_keyboard_input_t *input,
    frog_keyboard_event_t *event
)
{
    frog_keyboard_source_t source;
    frog_scancode_source_config_t *config;
    frog_scancode_result_t source_result;
    frog_keyboard_decode_result_t decode_result;
    uint8_t scancode_byte;

    if (input == NULL || event == NULL) {
        return FROG_KEYBOARD_POLL_ERROR;
    }

    for (;;) {
        source = input->owner != FROG_KEYBOARD_SOURCE_NONE ?
                 input->owner : input->next_source;
        config = frog_keyboard_source_config(input, source);
        source_result = config->poll == NULL ? FROG_SCANCODE_EMPTY :
                        config->poll(config->context, &scancode_byte);

        if (source_result == FROG_SCANCODE_EMPTY &&
            input->owner == FROG_KEYBOARD_SOURCE_NONE) {
            source = frog_keyboard_other_source(source);
            config = frog_keyboard_source_config(input, source);
            source_result = config->poll == NULL ? FROG_SCANCODE_EMPTY :
                            config->poll(config->context, &scancode_byte);
        }
        if (source_result == FROG_SCANCODE_EMPTY) {
            return FROG_KEYBOARD_POLL_EMPTY;
        }
        if (source_result == FROG_SCANCODE_ERROR) {
            frog_keyboard_recover_source(input, source);
            return FROG_KEYBOARD_POLL_ERROR;
        }

        decode_result = frog_keyboard_decode_set2(
            &input->keyboard, scancode_byte, event
        );
        if (decode_result == FROG_KEYBOARD_DECODE_ERROR) {
            frog_keyboard_recover_source(input, source);
            return FROG_KEYBOARD_POLL_ERROR;
        }
        if (decode_result == FROG_KEYBOARD_DECODE_PENDING) {
            input->owner = source;
            continue;
        }

        input->owner = FROG_KEYBOARD_SOURCE_NONE;
        input->next_source = frog_keyboard_other_source(source);
        return FROG_KEYBOARD_POLL_EVENT;
    }
}

frog_scancode_result_t frog_ps2_scancode_poll(
    void *context,
    uint8_t *scancode_byte
)
{
    uint32_t status;
    frog_ps2_entry_t entry;
    (void)context;

    if (scancode_byte == NULL) {
        return FROG_SCANCODE_ERROR;
    }
    status = frog_ps2_status_read_raw();
    if ((status & FROG_MMIO_PS2_STATUS_ERROR_MASK) != 0u) {
        return FROG_SCANCODE_ERROR;
    }
    if (!frog_ps2_try_read(&entry)) {
        return FROG_SCANCODE_EMPTY;
    }
    if (entry.parity_error || entry.frame_error) {
        return FROG_SCANCODE_ERROR;
    }
    *scancode_byte = entry.scan_code;
    return FROG_SCANCODE_BYTE;
}

frog_scancode_result_t frog_uart_scancode_poll(
    void *context,
    uint8_t *scancode_byte
)
{
    uint32_t status;
    (void)context;

    if (scancode_byte == NULL) {
        return FROG_SCANCODE_ERROR;
    }
    status = frog_uart_status();
    if ((status & FROG_MMIO_UART_STATUS_INPUT_READY_MASK) != 0u) {
        return frog_uart_try_getc(scancode_byte) ?
               FROG_SCANCODE_BYTE : FROG_SCANCODE_EMPTY;
    }
    return (status & FROG_MMIO_UART_STATUS_INPUT_OVERFLOW_MASK) != 0u ?
           FROG_SCANCODE_ERROR : FROG_SCANCODE_EMPTY;
}

void frog_ps2_scancode_recover(void *context)
{
    (void)context;
    frog_ps2_clear_fifo();
    frog_ps2_clear_errors();
}

void frog_uart_scancode_recover(void *context)
{
    (void)context;
    frog_uart_clear_rx();
    frog_uart_clear_errors();
}
