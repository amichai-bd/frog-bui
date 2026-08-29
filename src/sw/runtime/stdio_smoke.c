#include <stdbool.h>
#include <stddef.h>
#include <stdarg.h>
#include <stdint.h>

#include <frog/ps2.h>
#include <frog/stdio.h>
#include <frog/vga_text.h>

typedef struct {
    const uint8_t *bytes;
    size_t count;
    size_t index;
} frog_stdio_smoke_source_t;

static frog_scancode_result_t frog_stdio_smoke_poll(
    void *context,
    uint8_t *scancode_byte
)
{
    frog_stdio_smoke_source_t *source =
        (frog_stdio_smoke_source_t *)context;

    if (source == NULL || scancode_byte == NULL) {
        return FROG_SCANCODE_ERROR;
    }
    if (source->index >= source->count) {
        return FROG_SCANCODE_EMPTY;
    }
    *scancode_byte = source->bytes[source->index++];
    return FROG_SCANCODE_BYTE;
}

static frog_scancode_source_config_t frog_stdio_smoke_config(
    frog_stdio_smoke_source_t *source
)
{
    frog_scancode_source_config_t config = {
        frog_stdio_smoke_poll, NULL, source
    };
    return config;
}

static bool frog_stdio_smoke_text(size_t row, const char *expected)
{
    size_t column = 0u;

    while (expected[column] != '\0') {
        uint8_t actual;
        if (!frog_vga_text_read(row, column, &actual) ||
            actual != (uint8_t)expected[column]) {
            return false;
        }
        ++column;
    }
    return true;
}

static int frog_stdio_smoke_vprintf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vprintf(format, arguments);
    va_end(arguments);
    return result;
}

static int frog_stdio_smoke_vscanf(const char *format, ...)
{
    va_list arguments;
    int result;

    va_start(arguments, format);
    result = frog_vscanf(format, arguments);
    va_end(arguments);
    return result;
}

static uint32_t frog_stdio_smoke_one(bool use_uart)
{
    static const uint8_t bytes[] = {0x1cu, 0x23u, 0x1cu, 0x5au};
    frog_stdio_smoke_source_t source = {bytes, sizeof(bytes), 0u};
    frog_stdio_smoke_source_t empty = {NULL, 0u, 0u};
    frog_scan_string_t name;
    char name_bytes[4] = {0};

    frog_vga_text_clear();
    frog_stdio_init_sources(
        frog_stdio_smoke_config(use_uart ? &empty : &source),
        frog_stdio_smoke_config(use_uart ? &source : &empty)
    );
    name.data = name_bytes;
    name.capacity = sizeof(name_bytes);

    if ((use_uart ? frog_stdio_smoke_vprintf("Name? ") :
                    frog_printf("Name? ")) != 6 ||
        (use_uart ? frog_stdio_smoke_vscanf("%3s", &name) :
                    frog_scanf("%3s", &name)) != 1 ||
        name_bytes[0] != 'a' || name_bytes[1] != 'd' ||
        name_bytes[2] != 'a' || name_bytes[3] != '\0' ||
        (use_uart ? frog_stdio_smoke_vprintf("Hello %s!", name_bytes) :
                    frog_printf("Hello %s!", name_bytes)) != 10 ||
        !frog_stdio_smoke_text(0u, "Name? ada") ||
        !frog_stdio_smoke_text(1u, "Hello ada!")) {
        return 1u;
    }
    return source.index == source.count ? 0u : 1u;
}

uint32_t frog_stdio_smoke(void)
{
    uint32_t errors =
        frog_stdio_smoke_one(false) + frog_stdio_smoke_one(true);

    frog_stdio_init();
    if ((frog_ps2_control_read_raw() &
         FROG_MMIO_PS2_CONTROL_ENABLE_MASK) == 0u) {
        ++errors;
    }
    return errors;
}
