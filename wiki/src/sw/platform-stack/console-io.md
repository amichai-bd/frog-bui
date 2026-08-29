# Freestanding Console I/O Contract

The FROG console-I/O library provides caller-owned VGA cursor state, generic
character input/output callbacks, a fixed formatting and scanning subset, and
checked 32-bit conversion. It is a small freestanding application library, not
a hosted `stdio` implementation.

The reusable callback API is `frog/console_io.h`; the implementation is
`src/sw/runtime/console_io.c`. It allocates no memory, uses no files, owns no
global cursor or line buffer, and does not require a hosted C library. The
default platform facade is `frog/stdio.h` with `src/sw/runtime/stdio.c`.

## Types And Backend Boundary

`frog_output_t` contains a `putc(context, character)` callback. The callback
returns `true` only when it accepted the character. `frog_input_t` contains a
`getc(context, &character)` callback plus caller-provided line storage and its
capacity. A scanning input callback is blocking: it returns `true` with one
character, or `false` on input failure.

`frog_console_t` owns `row`, `column`, and the explicit `clipped` end-of-screen
state. `frog_scan_string_t` pairs a `%s` destination with its real capacity so
the scanner can validate the format width before writing.

The generic callback boundary keeps formatting and scanning independent of
transport. `frog_console_output_init` adapts a VGA `frog_console_t` to
`frog_output_t`. An application may adapt Issue #184 input with a wrapper that
calls `frog_uart_getc`; it reuses the FIFO blocking/readiness/MMIO implementation
and adds no second UART path. The
existing `frog_console_input_poll` and `frog_console_input_poll_ps2` remain the
nonblocking character layer for games and event loops. This library changes no
UART, PS/2, VGA storage, or MMIO contract.

## Return And Error Contract

Successful `frog_output_printf`/`frog_output_vprintf` calls return the number
of characters accepted by the output callback. Successful
`frog_input_scanf`/`frog_input_vscanf` calls return the number of assignments.
The default `frog_printf`/`frog_vprintf` and `frog_scanf`/`frog_vscanf` preserve
those return contracts. The negative I/O errors are:

| Value | Meaning |
| --- | --- |
| `FROG_IO_ERROR_INVALID_ARGUMENT` (`-1`) | Required object, callback, format, buffer, or output pointer is invalid. |
| `FROG_IO_ERROR_FORMAT` (`-2`) | The format uses unsupported or unsafe syntax. Format validation happens before callback I/O. |
| `FROG_IO_ERROR_OUTPUT` (`-3`) | The output callback rejected a character; an accepted prefix may already be visible. |
| `FROG_IO_ERROR_INPUT` (`-4`) | Input failed before a complete line, or supplied an embedded NUL. |
| `FROG_IO_ERROR_TRUNCATED` (`-5`) | A line exceeded caller storage; the complete physical line was consumed and the stored prefix is NUL-terminated. |

If scanning reaches a conversion or literal mismatch, it returns the number of
assignments already completed, including zero. A failed conversion never
modifies its destination. Invalid scan syntax and line input failures return a
negative error before assignments occur.

## VGA Console Operations

`frog_console_init` selects row zero, column zero, and clears `clipped` without
changing display memory. `frog_console_clear` fills all 80x30 visible cells
with spaces and resets that state. `frog_console_set_cursor` accepts only a
visible row/column and clears `clipped`; invalid coordinates change nothing.
`frog_console_get_cursor` requires both output pointers and valid stored cursor
coordinates; failure changes neither output.

`frog_console_putc`, `frog_console_write`, and `frog_console_write_n` use only
the bounded `frog_vga_text_write`/clear primitives. The string functions return
the number of input characters accepted. Control behavior is fixed:

| Character | Behavior |
| --- | --- |
| Printable/other byte | Write the current cell, then advance. Column 79 wraps to column zero of the next row. |
| LF (`\n`) | Move to column zero of the next row without writing. |
| CR (`\r`) | Move to column zero of the current row and recover from clipping. |
| Tab (`\t`) | Write spaces through the next four-column tab stop, using normal wrapping. |
| Backspace or DEL | Move one cell backward (wrapping to the preceding row), replace that cell with space, and leave the cursor there. At origin it blanks the origin. In clipped state it blanks the final cell and recovers. |

There is no scrolling. Writing the final visible cell succeeds, leaves the
cursor at row 29/column 79, and sets `clipped`. A later printable character or
tab is rejected; LF on the final row also sets `clipped` and fails. CR,
backspace, clear, or a valid cursor set recovers. No operation dereferences a
cell outside the visible grid.

## Formatted Output

`frog_output_printf(output, format, ...)` and `frog_output_vprintf` support
exactly:

- `%c` from an `int` argument;
- `%s` from a non-null NUL-terminated string;
- `%d` from a 32-bit signed integer;
- `%u` from a 32-bit unsigned integer;
- `%x` and `%X` from a 32-bit unsigned integer, without a prefix; and
- `%%` for a literal percent sign.

Zero emits `0`; signed decimal handles `INT32_MIN` through unsigned magnitude;
hexadecimal suppresses leading zeroes. Flags, widths, precision, length
modifiers, positional arguments, `%n`, floating point, and every unlisted
conversion return `FROG_IO_ERROR_FORMAT` before output. A null `%s` returns
`FROG_IO_ERROR_INVALID_ARGUMENT`.

## Checked Parsing

`frog_parse_i32`, `frog_parse_u32`, and `frog_parse_hex32` consume the complete
NUL-terminated string and modify the output only on `FROG_PARSE_OK`. The result
enum distinguishes invalid arguments, empty input, malformed input, trailing
characters, a negative unsigned value, and overflow.

Decimal accepts an optional leading `+`; signed decimal additionally accepts
one leading `-`. Hexadecimal accepts an optional `+` and optional `0x`/`0X`
prefix. At least one digit is required. Whitespace, embedded signs, separators,
and trailing characters are rejected. Signed range is `INT32_MIN` through
`INT32_MAX`; unsigned and hex range is zero through `UINT32_MAX`.

## Line Input And Scanning

`frog_input_init` requires a callback, non-null caller line buffer, and capacity
from one through `INT32_MAX + 1`. `frog_readline` always reserves the final byte for NUL, consumes
through CR or LF, and does not store the terminator. Backspace and DEL remove
one buffered character. Empty lines succeed with length zero. When the buffer
fills, remaining input is discarded through the terminator and the function
returns `FROG_IO_ERROR_TRUNCATED`; this prevents leftover bytes from becoming a
second partial scan. Backspace first removes discarded overflow characters and
then stored characters, so editing back within bounds can recover success.

`frog_input_scanf` and `frog_input_vscanf` first validate the complete format
and then block in `frog_readline`. They support:

- `%c`, which consumes one character without skipping whitespace;
- `%d`, `%u`, and `%x`, which skip leading whitespace and use the checked
  32-bit parsers;
- `%<width>s`, which skips leading whitespace and copies at most `width`
  non-whitespace characters to a `frog_scan_string_t *`; and
- `%%`, literals, and format whitespace.

Width is required only for `%s`; width on another conversion is unsupported.
For `%s`, width must be positive and strictly less than the destination's
capacity, guaranteeing a trailing NUL. An omitted width, null destination,
zero capacity, or width that cannot fit performs no string assignment.
Unsupported flags, suppression, precision, length modifiers, unbounded `%s`,
and other conversions return `FROG_IO_ERROR_FORMAT` without consuming input.

## Default FROG Stdio Facade

`frog/stdio.h` exposes `frog_printf`, `frog_vprintf`, `frog_scanf`, and
`frog_vscanf` with no explicit context argument. `frog_stdio_init` binds one
static 128-byte line buffer and one VGA cursor to the existing output engine,
and binds one `frog_keyboard_input_t` to physical PS/2 plus packet-UART Set-2
sources. Initialization enables the physical PS/2 receiver and clears stale
source FIFO/error state but does not clear VGA memory.
`frog_stdio_init_sources` replaces only the two source callbacks for
deterministic tests.

The input callback polls until the unified keyboard layer returns a pressed
ASCII event. Empty is ordinary blocking wait. A source or decoder error is
recovered by `frog_keyboard_input_poll` and surfaces as
`FROG_IO_ERROR_INPUT`; the facade does not retry it. Accepted characters echo
through the same VGA cursor. Set-2 Enter remains CR for line termination but is
echoed as LF, while Backspace uses the console's erase behavior. This is the
project's small polling line discipline.

The familiar names do not imply libc compatibility. There are no `FILE`
objects, descriptors, streams, allocation, filesystem, locale, floating point,
interrupts, scheduler, or unbounded strings. Programs that need alternate
backends or nonblocking behavior continue to use `frog/console_io.h` and
`frog/keyboard_input.h` directly.

This facade deliberately migrates the former context-bearing short names:
`frog_printf(&output, ...)` becomes `frog_output_printf(&output, ...)`,
`frog_vprintf` becomes `frog_output_vprintf`, `frog_scanf(&input, ...)` becomes
`frog_input_scanf(&input, ...)`, and `frog_vscanf` becomes
`frog_input_vscanf`. All checked-in consumers use the explicit names; the short
names now always mean default VGA/unified-keyboard stdio.

## RV32I And Validation Contract

Formatting and parsing use comparisons, subtraction, addition, multiplication
by ten, and shifts. The implementation source contains no runtime division or
modulo operation and requires no M-extension instruction or divide/modulo
compiler helper. Review evidence must inspect the RV32I ELF/map/symbols and
disassembly for unresolved compiler runtime, hosted-libc, allocation, or file
symbols in addition to compiling the source.

The `c-smoke` image executes cursor/control boundaries, every output
conversion, `INT32_MIN`, zero, unsigned maxima, parser error classes, line
editing/truncation, scan assignment counts, unsafe formats, bounded strings,
and the same default-facade `ada` scan through PS/2 and UART source adapters.
Its SoC test loads all four image memories, compares the committed RV32I stream
with the independent model, requires signature `0x46524f47`, and observes final
VGA cells. Host execution of the same self-check supplies a fast guarded-memory
unit test; only `-software_image_sim -selector c-smoke` is target execution.

## Related Contracts

- [Software BKM](../BKM-sw.md)
- [Platform libraries](platform-libraries.md)
- [Display primitives](display.md)
- [Program integration](program-integration.md)
- [SoC integration tests](../../dv/tests/soc-integration.md)
