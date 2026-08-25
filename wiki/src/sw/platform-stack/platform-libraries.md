# Platform Software Library Contract

The FROG platform library is a small freestanding C interface over the shared
memory map. Display helpers are bounds-safe, keyboard translation owns only
caller-provided PS/2 Set-2 bytes, and console polling depends on an explicit
nonblocking source callback rather than undocumented hardware readiness.

## Public Header Ownership

| Header | Contract |
| --- | --- |
| `frog/mmio.h` | Volatile 32-bit MMIO access plus masked helpers for implemented LEDs, seven-segment displays, switches, keys, VGA color, and VGA status. |
| `frog/vga_text.h` | 80x30 text layout and bounded cell read/write, fill, clear, and string operations. |
| `frog/vga_font.h` | 256-glyph x 16-row font layout and bounded row/glyph operations. |
| `frog/font_cp437.h` | Declaration of the complete packed CP437 source asset in `.vga_font`. |
| `frog/ps2.h` | Raw PS2 data/status/control words, typed FIFO entries, distinct control read/write masks, enable/clear controls, FIFO count, and nonblocking pop. |
| `frog/uart.h` | CPU application-terminal status/readiness, blocking byte RX/TX, strings/lines, and FIFO/error clear controls. |
| `frog/keyboard.h` | Caller-owned PS/2 Set-2 prefix/modifier state and typed key events. |
| `frog/console_input.h` | Caller-owned keyboard state, callback-driven nonblocking character polling, and the state-aware PS2 callback adapter. |
| `frog/console_io.h` | Caller-owned VGA cursor, generic character backends, fixed `printf`/`scanf`, checked 32-bit parsing, and bounded line storage. |

Public declarations stay in `src/sw/include/frog/`. Nontrivial implementations
stay in `src/sw/runtime/`; they do not allocate memory, call host services, keep
hidden global state, or depend on a hosted C library.

## Application UART

`frog_uart_rx_ready` and `frog_uart_tx_ready` are polling predicates.
`frog_uart_getc` and `frog_uart_putc` block until their respective predicate is
true; `frog_uart_puts` sends bytes through the same handshake. `frog_uart_getline`
reads through CR/LF, stores at most `capacity-1` bytes, and always NUL-terminates
a non-null, nonzero-capacity buffer. The API is allocation-free and does not
provide formatted I/O; `printf`/`scanf` remain outside Issue #184.

`frog_uart_active` reflects the synchronized board mode. On DE10-Lite SW9 must
be one for application I/O. RX data reads pop exactly one buffered byte; clear
helpers emit write-one pulses. Software can inspect sticky overflow/frame/TX
reject fields through `frog_uart_status`.

## Display Behavior

All text and font functions validate their complete index before touching
volatile memory. A failed read/write returns `false`; reads also require a
non-null destination. `frog_vga_text_fill` changes only the 2400 visible cells,
not the unused tail of the 4 KiB region. `frog_vga_text_clear` fills those cells
with CP437/ASCII space.

`frog_vga_text_write_string` starts at one valid cell, copies bytes in row-major
order, may continue onto the next row, and stops at either `NUL` or the end of
the visible grid. It does not interpret newline, maintain a cursor, or scroll.
Font row helpers use one byte per row, bit 0 first, as specified by
`display.md`; the glyph writer copies exactly 16 caller-provided rows.

## Keyboard Translation

`frog_keyboard_feed_set2` consumes one raw PS/2 Set-2 byte. Prefix bytes `E0`
and `F0` update caller-owned state and do not publish an event. The next scan
code publishes one make or break event, then clears the pending prefixes.
Break events and modifier events never publish a character.

For printable keys, `event.key` is the unshifted ASCII identity while
`event.ascii` contains the Shift/Caps-translated make character. Special keys
use `frog_key_code_t` values at `0x0100` and above.

The deterministic US-ASCII subset includes letters, the number row,
punctuation, space, Enter (`CR`), Backspace, Tab, and Escape. Left/right Shift
and Caps Lock affect letter case; Shift selects the documented number-row and
punctuation symbols. Caps Lock toggles on its make event. Extended events cover
right Control/Alt, arrows, Home/End, Insert/Delete, and Page Up/Down. A complete
but unsupported scan code still publishes `FROG_KEY_UNKNOWN` with no character,
so a caller can distinguish an unknown key from an incomplete prefix.

Typematic filtering, alternate layouts, Unicode, compose/dead keys, and full
keyboard identity coverage are not part of this API.

## Console Polling And PS2 Transport

`frog_console_input_feed_scancode` returns a character only for a pressed event
with nonzero ASCII. `frog_console_input_poll` repeatedly calls a source callback
until the callback reports no byte or the output capacity is full. It consumes
no additional source byte after reaching capacity and never blocks internally.

`frog_ps2_try_read` first checks `PS2_STATUS.valid`, then reads `PS2_DATA`; that
accepted data read pops one FIFO entry. The typed result retains the scan code
and its parity/frame flags. `frog_ps2_scancode_source` has the existing console
callback signature and requires its context to point to the caller's
`frog_console_input_t`. It consumes a malformed entry, resets that caller-owned
Set-2 state, and returns no scan code. Therefore a dropped `F0`/`E0` prefix or
modifier transition cannot change how a later clean entry is interpreted.

`frog_console_input_poll_ps2` routes through that state-aware callback and the
same bounded generic polling loop. Polling stops for the current call after a
malformed entry and the caller may poll again for the next entry. The path
remains nonblocking, allocation-free, and interrupt-free. Software should poll
often enough not to overflow the eight-entry FIFO and may inspect/clear sticky
diagnostics separately.

## Freestanding Console I/O

[`console-io.md`](console-io.md) owns the higher-level contract. Its output and
input objects contain caller-supplied character callbacks, so formatting and
scanning are not tied to UART, PS2, or VGA transport. `frog_console_t` adapts
the existing bounded VGA text primitives with an explicit cursor and clipped
end-of-screen state. Scanning uses caller-owned line storage and
`frog_scan_string_t` capacity metadata; unbounded `%s` is rejected.

The Issue #184 `frog_uart_getc`/`frog_uart_putc` functions may be wrapped as
callbacks without changing or duplicating their MMIO/readiness behavior. The
older `frog_console_input_poll*` APIs remain nonblocking and separate from the
complete-line blocking boundary used by `frog_scanf`.

## Software-Image Self-Check

The `c-smoke` selector explicitly compiles `uart.c`, `vga_text.c`, `vga_font.c`,
`keyboard.c`, `console_input.c`, `console_io.c`, and both platform/console
self-check sources. The target program:

- writes and reads representative text/font bytes and rejects invalid bounds;
- checks plain, shifted, caps-lock, break, extended, and unknown Set-2 paths;
- checks that console polling suppresses releases/modifiers and stops exactly
  at caller capacity; and
- checks cursor/control boundaries, every supported format conversion, checked
  parse failures and overflow, bounded line editing, scan assignment counts,
  and width-bounded strings; and
- writes `frog_smoke_signature = 0x46524f47` only when all platform checks pass.

A failure writes `0xbad00000 | error_count`. Builder dry-run and source-contract
unit tests prove the checked-in build wiring. The guarded host harness executes
the portable behavior, while `-software_image_sim -selector c-smoke` executes
the generated image through the CPU/SoC harness and retire reference model.

## Related Contracts

- `display.md` owns VGA memory layout, color/status, and initial assets.
- `mmio.md` owns implemented board-register helper semantics.
- `program-integration.md` owns selector and DV wiring.
- `wiki/src/rtl/MAS/MAS_memory_subsystem.md` remains authoritative for current
  implemented/deferred MMIO behavior.
