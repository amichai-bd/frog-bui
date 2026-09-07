# Platform Software Library Contract

The FROG platform library is a small freestanding C interface over the shared
memory map. Display helpers are bounds-safe, keyboard translation consumes
caller-provided Set-2 bytes, and the source-aware adapter arbitrates physical
PS/2 and packet-UART input without exposing either source to applications.

## Public Header Ownership

| Header | Contract |
| --- | --- |
| `frog/mmio.h` | Volatile 32-bit MMIO access plus masked helpers for implemented LEDs, seven-segment displays, switches, keys, VGA color, and VGA status. |
| `frog/vga_text.h` | 80x30 text layout and bounded cell read/write, fill, clear, and string operations. |
| `frog/vga_font.h` | 256-glyph x 16-row font layout and bounded row/glyph operations. |
| `frog/font_cp437.h` | Declaration of the complete packed CP437 source asset in `.vga_font`. |
| `frog/ps2.h` | Raw PS2 data/status/control words, typed FIFO entries, distinct control read/write masks, enable/clear controls, FIFO count, and nonblocking pop. |
| `frog/uart.h` | CPU application-input FIFO status/readiness, blocking and nonblocking byte reads, line reads, and FIFO/error clear controls. |
| `frog/keyboard.h` | Caller-owned strict Set-2 prefix/modifier state and source-free typed key events. |
| `frog/keyboard_input.h` | PS/2/UART tri-state sources, event-level arbitration/ownership, and explicit recovery. |
| `frog/console_input.h` | Source-free event-to-character projection plus the older callback-driven polling adapters. |
| `frog/console_io.h` | Caller-owned VGA cursor, generic character backends, fixed `printf`/`scanf`, checked 32-bit parsing, and bounded line storage. |

Public declarations stay in `src/sw/include/frog/`. Nontrivial implementations
stay in `src/sw/runtime/`; they do not allocate memory, call host services, keep
hidden global state, or depend on a hosted C library.

## UART Application Input

`frog_uart_try_getc` is the nonblocking byte read, `frog_uart_rx_ready` is the
polling predicate, and `frog_uart_getc` blocks until input is available. `frog_uart_getline`
reads through CR/LF, stores at most `capacity-1` bytes, and always NUL-terminates
a non-null, nonzero-capacity buffer. The API is allocation-free and does not
provide formatted I/O; formatting/scanning use the transport-independent console APIs.

RX data reads pop exactly one packet-delivered byte; clear helpers emit
write-one pulses. Software can inspect sticky rejected-packet overflow through
`frog_uart_status`. SW9 has no UART role and CPU output remains display-backed.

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

`frog_keyboard_decode_set2` consumes one Set-2 byte and distinguishes pending,
complete event, and malformed grammar. Prefix bytes `E0` and `F0` update
caller-owned state and do not publish an event. The next scan code publishes
one make or break event, then clears the pending prefixes. Only byte, `F0 byte`,
`E0 byte`, and `E0 F0 byte` forms are accepted; repeated or misordered prefixes
reset the decoder and report error. `frog_keyboard_feed_set2` remains the
boolean compatibility wrapper.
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

## Source-Aware Keyboard Input

`frog_keyboard_input_poll` combines two explicit nonblocking sources. A source
returns EMPTY, BYTE, or ERROR. Round-robin selection occurs only between
complete events. Once a source supplies `E0` or `F0`, it owns the decoder across
empty polls until that event completes or recovery resets the state. The other
source cannot interleave a byte into the pending event.

Source or decoder errors recover the owning source, reset prefixes/modifiers,
release ownership, and return `FROG_KEYBOARD_POLL_ERROR`. Explicit clear
recovers both sources. PS/2 error recovery clears its byte FIFO and diagnostics;
UART drains atomically accepted bytes before surfacing a rejected-packet
overflow and then clears its input FIFO/diagnostics. Applications consume only
`frog_keyboard_event_t` and never branch on source. Exact semantics and host
packet mapping are in [`uart-keyboard-input.md`](uart-keyboard-input.md).

## Console Polling And PS2 Transport

`frog_console_input_feed_event` projects a complete event to a character only
for a pressed event with nonzero ASCII. `frog_console_input_feed_scancode`
retains the older single-source decoder path and returns a character only for a pressed event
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

The Issue #184 `frog_uart_getc` function may be wrapped as an input callback
without changing or duplicating its MMIO/readiness behavior. The
older `frog_console_input_poll*` APIs remain nonblocking and separate from the
complete-line blocking boundary used by the callback-based
`frog_input_scanf` engine and default `frog_scanf` facade.

`frog/stdio.h` owns one default VGA cursor, one bounded line buffer, and one
unified keyboard-input state. Its familiar FROG-prefixed formatted functions
delegate to the callback engine; the only platform policy it adds is polling,
VGA echo, CR-to-LF echo for Enter, and explicit propagation of recovered source
errors. Applications still use the source-free keyboard event API and cannot
tell whether PS/2 or UART supplied a line.

## Software-Image Self-Check

The `c-smoke` selector explicitly compiles `uart.c`, `vga_text.c`, `vga_font.c`,
`keyboard.c`, `keyboard_input.c`, `console_input.c`, `console_io.c`, `stdio.c`,
and the platform/console/stdio self-check sources. The target program:

- writes and reads representative text/font bytes and rejects invalid bounds;
- checks plain, shifted, caps-lock, break, extended, and unknown Set-2 paths;
- checks strict prefix errors, source ownership, fair complete-event
  arbitration, EMPTY/BYTE/ERROR distinction, clear, and recovery;
- checks that console polling suppresses releases/modifiers and stops exactly
  at caller capacity; and
- checks cursor/control boundaries, every supported format conversion, checked
  parse failures and overflow, bounded line editing, scan assignment counts,
  width-bounded strings, and identical default scanning from PS/2/UART; and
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


## Directional input (joystick and keyboard)

`frog/directional_input.h` and `runtime/directional_input.c` provide a small,
nonblocking helper for applications on the joystick-enabled DE10-Lite image.
Add `runtime/joystick.c` and `runtime/directional_input.c` to the application's
software-image manifest.
There is no allocation, hidden global state, event queue, or game policy.

- `frog_directional_input_key(character)` maps upper/lowercase WASD to
  `FROG_INPUT_LEFT/RIGHT/UP/DOWN`; other keys map to `FROG_INPUT_CENTER`.
- Each application drains its existing keyboard input, retaining the last
  direction while handling other keys itself. Pass that direction (or CENTER
  when none arrived this update) to `frog_directional_input_direction()`.
  Keyboard wins this update; otherwise joystick tilt supplies the direction.
  A held tilt participates again on the next update. CENTER means no request.
- Joystick mapping preserves the verified board profile: centers X=1350,
  Y=1360, dead zone 450 counts, dominant axis, X winning exact diagonal ties.
  This is a profile for the verified 3.3 V wiring, not automatic calibration.
- Initialize caller-owned `frog_directional_input_t` with
  `frog_directional_input_init()`. Sample with `frog_directional_input_sample()`
  during delays; `button_pressed` records the sampled level.
  `frog_directional_input_take_press()` samples and consumes one pending rising
  edge. A held button generates one action; a held-at-init button requires a
  release/press. Multiple unconsumed presses coalesce into one pending action.
  Input is already debounced by FPGA MMIO; no second debounce is added.

Future games and VGA cursors call the direction helper once per application
update, then apply their own movement/bounds rules. Keyboard and joystick
coexist through that call with no mode selector. Keyboard transport remains in
`keyboard_input.h`; the helper does not consume unrelated command keys.
Laptop keyboard use still requires focus in the GUI's keyboard controller.

For example, after collecting the keyboard character for this update:

```c
#include <frog/directional_input.h>

frog_input_direction_t requested = frog_directional_input_direction(
    frog_directional_input_key(character));
/* Apply requested to this application's movement/bounds rules. */
```

Pass CENTER if no directional key arrived. Do not retain an old keyboard
direction as new input on every update. See the [hardware guide](../../fpga/de10_lite/joystick.md)
for wiring, board scaling and raw UART checks, and the
[GUI contract](../../../tools/uart-gui/specs.md) for controller activation/layouts.

Snake is the first adopter. Its reversal check, last-key collection, Enter/R/Q,
pause toggle (P OR joystick click), timing, and movement remain application-owned.
Existing console cursors are text-output positions and `vga-pixel-smoke` is a
finite validation program, so neither is changed into an interactive demo.

Tic-Tac-Toe is the second adopter: it calls `frog_joystick_direction()` and
the shared button-edge helper, while retaining digit selection and its own
3x3 cursor bounds/100 ms center rearm. Its direct digit selection needs no
WASD arbitration. Applications must opt in by calling the APIs; Tetris remains
keyboard-only. See [program controls](../programs.md).

Validation: the software-demo host harness tests shared key mapping, dead-zone
boundaries/ties, priority, independent caller states, held-at-init suppression,
and retained taps, alongside Snake's PS/2/UART arbitration and reversal tests.


### Joystick-only direction API

`frog/joystick.h` exposes `frog_joystick_direction()` independently of keyboard
arbitration, alongside the raw X/Y and `frog_joystick_button_pressed()` accessors
included from `mmio.h`. Its implementation is `runtime/joystick.c`; joystick-only
applications need only that runtime source, not `directional_input.c`.
It returns the shared `frog_input_direction_t` vocabulary: `FROG_INPUT_CENTER`,
`FROG_INPUT_LEFT`, `FROG_INPUT_RIGHT`, `FROG_INPUT_UP`, `FROG_INPUT_DOWN`.
The existing centers, dead zone, dominant-axis rule, and tie behavior above
remain unchanged. The direction type lives in the joystick header so the
joystick API has no dependency on the combined keyboard/joystick layer.

The software path is raw ADC -> public X/Y reads ->
`frog_joystick_direction()` -> `frog_directional_input_direction()` -> application.
Only `joystick.c` owns the analog-to-direction mapping. The higher layer chooses
keyboard priority and retains its separate button-edge tracking; Snake still
owns reversal prevention and other game rules. No FPGA or MMIO behavior changes.
