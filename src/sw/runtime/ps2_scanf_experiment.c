#include <stdbool.h>
#include <stdint.h>

#include <frog/console_input.h>
#include <frog/console_io.h>
#include <frog/mmio.h>
#include <frog/ps2.h>

#define FROG_PS2_SCANF_PASS 0x50533253u
#define FROG_PS2_SCANF_BAD  0xbad20000u

typedef struct {
    uint32_t signature;
    int32_t first_assignments;
    int32_t first_value;
    uint32_t errors;
} frog_ps2_scanf_report_t;

volatile frog_ps2_scanf_report_t frog_demo_signature
    __attribute__((section(".frog_signature")));

static uint32_t scan_i32(
    frog_ps2_input_session_t *session,
    frog_input_t *input,
    int32_t expected
)
{
    int32_t value = -987654321;
    int result;

    if (!frog_ps2_input_begin(session)) {
        return 1u;
    }
    if ((frog_ps2_status_read_raw() &
         (FROG_MMIO_PS2_STATUS_VALID_MASK |
          FROG_MMIO_PS2_STATUS_ERROR_MASK)) != 0u) {
        frog_ps2_input_end(session);
        return 1u;
    }
    result = frog_scanf(input, "%d", &value);
    frog_ps2_input_end(session);
    return result == 1 && value == expected ? 0u : 1u;
}

static uint32_t expect_bad_line(
    frog_ps2_input_session_t *session,
    frog_input_t *input,
    frog_ps2_input_error_t expected_error
)
{
    int32_t value = 0x12345678;
    int result;

    if (!frog_ps2_input_begin(session)) {
        return 1u;
    }
    result = frog_scanf(input, "%d", &value);
    frog_ps2_input_end(session);
    return result == FROG_IO_ERROR_INPUT && value == 0x12345678 &&
           session->last_error == expected_error ? 0u : 1u;
}

int main(void)
{
    frog_ps2_input_session_t session;
    frog_input_t input;
    char line[16];
    char word[4] = {0};
    frog_scan_string_t destination = {word, sizeof(word)};
    uint32_t errors = 0u;
    int result;

    frog_ps2_input_init(&session);
    if (!frog_input_init(
            &input,
            frog_ps2_input_getc,
            &session,
            line,
            sizeof(line)
        )) {
        frog_demo_signature.signature = FROG_PS2_SCANF_BAD | 1u;
        return 0;
    }

    while ((frog_switches_read() & 1u) == 0u) {
    }
    if ((frog_ps2_status_read_raw() & FROG_MMIO_PS2_STATUS_VALID_MASK) != 0u) {
        ++errors;
    }

    {
        int32_t value = -1;

        if (!frog_ps2_input_begin(&session)) {
            ++errors;
        } else {
            frog_demo_signature.first_assignments =
                frog_scanf(&input, "%d", &value);
            frog_demo_signature.first_value = value;
            frog_ps2_input_end(&session);
            if (frog_demo_signature.first_assignments != 1 || value != 123) {
                ++errors;
            }
        }
    }
    errors += scan_i32(&session, &input, 13);

    if (!frog_ps2_input_begin(&session)) {
        ++errors;
    } else {
        result = frog_scanf(&input, "%3s", &destination);
        frog_ps2_input_end(&session);
        if (result != 1 || word[0] != 'A' || word[1] != 'A' ||
            word[2] != 'B' || word[3] != '\0') {
            ++errors;
        }
    }

    if (!frog_ps2_input_begin(&session)) {
        ++errors;
    } else {
        while (!session.console.keyboard.left_shift) {
            char ignored;
            frog_ps2_char_result_t poll =
                frog_ps2_input_try_getc(&session, &ignored);
            if (poll != FROG_PS2_CHAR_NONE) {
                ++errors;
                break;
            }
        }
        frog_ps2_input_end(&session);
    }
    errors += scan_i32(&session, &input, 0);

    errors += expect_bad_line(
        &session, &input, FROG_PS2_INPUT_ERROR_PARITY
    );
    errors += scan_i32(&session, &input, 123);
    errors += expect_bad_line(
        &session, &input, FROG_PS2_INPUT_ERROR_FRAME
    );
    errors += scan_i32(&session, &input, 81);

    if (!frog_ps2_input_begin(&session)) {
        ++errors;
    } else {
        int32_t unchanged = 0x23456789;

        while ((frog_switches_read() & 2u) == 0u) {
        }
        result = frog_scanf(&input, "%d", &unchanged);
        frog_ps2_input_end(&session);
        if (result != FROG_IO_ERROR_INPUT || unchanged != 0x23456789 ||
            session.last_error != FROG_PS2_INPUT_ERROR_OVERFLOW ||
            (frog_ps2_status_read_raw() &
             FROG_MMIO_PS2_STATUS_OVERFLOW_MASK) == 0u) {
            ++errors;
        }
    }
    errors += scan_i32(&session, &input, 64);

    if (!frog_ps2_input_begin(&session)) {
        ++errors;
    } else {
        while ((frog_switches_read() & 4u) == 0u) {
        }
        frog_ps2_input_end(&session);
        if (frog_ps2_fifo_count(frog_ps2_status_read_raw()) == 0u) {
            ++errors;
        }
    }
    errors += scan_i32(&session, &input, 7);

    frog_demo_signature.errors = errors;
    frog_demo_signature.signature = errors == 0u ?
                                    FROG_PS2_SCANF_PASS :
                                    FROG_PS2_SCANF_BAD |
                                    (errors & 0x0000ffffu);
    return 0;
}
