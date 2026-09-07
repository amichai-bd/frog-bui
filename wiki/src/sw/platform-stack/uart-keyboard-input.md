# UART Keyboard Input

Issue #180 lets a laptop keyboard and the physical PS/2 keyboard feed the same
software event API without adding another UART endpoint or exposing the source
to applications:

```text
laptop key -> Python Set-2 mapping -> packet APPLICATION_INPUT -> UART FIFO --+
                                                                           |
physical keyboard -> PS/2 receiver -> PS/2 FIFO ----------------------------+
                                                                           v
                 source-aware Set-2 adapter -> frog_keyboard_event_t
                                                   |
                                                   v
                           FROG polling stdio -> bounded program objects
```

The packet dispatcher and both hardware FIFOs remain unchanged. Software that
uses the shared UART application-input FIFO must choose one interpretation for
that stream: raw bytes through `frog/uart.h`, or Set-2 keyboard bytes through
`frog/keyboard_input.h`. Mixing raw characters and Set-2 bytes in one consumer
is not defined.

## Source And Event Contracts

Each source poll returns exactly one of `FROG_SCANCODE_EMPTY`,
`FROG_SCANCODE_BYTE`, or `FROG_SCANCODE_ERROR`. Empty is ordinary nonblocking
state. Error requests explicit source recovery and decoder reset; it is not
silently treated as empty.

`frog_keyboard_input_poll` arbitrates complete Set-2 events and publishes only
`frog_keyboard_event_t`. An application therefore has no UART-versus-PS/2
branch. When neither source owns an event, arbitration starts with the
round-robin `next_source`, checks the other source only if the first is empty,
and gives the source that completes an event the next turn to the other source.

After a source supplies `E0` or `F0`, it owns the decoder until the complete
event is decoded. Ownership persists while that source is empty; bytes queued
by the other source cannot complete or interleave with the pending event. The
accepted grammar is:

- one non-prefix byte;
- `F0` plus one non-prefix byte;
- `E0` plus one non-prefix byte; or
- `E0 F0` plus one non-prefix byte.

Repeated or misordered prefixes are decoder errors. `F0 E0`, `E0 E0`, and
`F0 F0` are rejected rather than reinterpreted. A source error, decoder error,
explicit `frog_keyboard_input_clear`, or software reset releases ownership and
resets pending prefixes and modifier state. There is no timeout, retry, pacing,
or synthesized release.

PS/2 sticky or per-entry errors are byte-granular and make the remaining stream
ambiguous, so PS/2 recovery clears its FIFO, sticky errors, and raw-clock
activity diagnostic before decoding continues. An accepted UART
`APPLICATION_INPUT` packet is atomic. Consequently,
ready UART bytes are drained before a sticky rejected-packet overflow is
reported; once the FIFO is empty the overflow is `ERROR`, and recovery clears
the UART input FIFO and sticky error.

## Host Mapping And Packet Boundaries

`input-key <key> --action press|release|tap` maps a named key to Set-2. A make
event is one packet and a release event is one packet. Nonextended release is
`F0 code`; extended release is `E0 F0 code`. A tap sends make then release as
two independently acknowledged packets.

`interactive-keyboard` maps PowerShell keys to the same events. Uppercase and
shifted punctuation use this exact order: left-Shift make, key make, key break,
left-Shift break. Extended navigation keys use `E0` make/break sequences.
Repeated console keys produce repeated complete taps. The tool stops on an
unsupported mapping or first failed acknowledgement and does not retry or send
a compensating release.

The canonical make-byte mapping is:

| Group | Exact `input-key` name and make bytes |
| --- | --- |
| Letters | `a=1C`, `b=32`, `c=21`, `d=23`, `e=24`, `f=2B`, `g=34`, `h=33`, `i=43`, `j=3B`, `k=42`, `l=4B`, `m=3A`, `n=31`, `o=44`, `p=4D`, `q=15`, `r=2D`, `s=1B`, `t=2C`, `u=3C`, `v=2A`, `w=1D`, `x=22`, `y=35`, `z=1A` |
| Number row | `1=16`, `2=1E`, `3=26`, `4=25`, `5=2E`, `6=36`, `7=3D`, `8=3E`, `9=46`, `0=45` |
| Punctuation | `grave=0E`, `minus=4E`, `equals=55`, `left-bracket=54`, `right-bracket=5B`, `backslash=5D`, `semicolon=4C`, `apostrophe=52`, `comma=41`, `period=49`, `slash=4A` |
| Basic keys | `space=29`, `enter=5A`, `backspace=66`, `tab=0D`, `escape=76` |
| Modifiers | `left-shift=12`, `right-shift=59`, `caps-lock=58`, `left-control=14`, `left-alt=11`, `right-control=E0 14`, `right-alt=E0 11` |
| Navigation | `up=E0 75`, `down=E0 72`, `left=E0 6B`, `right=E0 74`, `home=E0 6C`, `end=E0 69`, `insert=E0 70`, `delete=E0 71`, `page-up=E0 7D`, `page-down=E0 7A` |

Release bytes follow only the grammar above: prepend `F0` to a nonextended
make, or insert `F0` after `E0` for an extended make. The Python unit test owns
an independent literal copy of this table so a changed constant cannot validate
itself.

Raw `application-input` remains available for deliberately raw-byte test
images. User-facing interactive programs, including `fpga-demo`, consume
Set-2 through `frog_keyboard_input.h`; the GUI does not create a raw
game-specific input branch.

`frog/stdio.h` is the blocking consumer for simple programs. It polls this
same event API, filters to pressed ASCII characters, echoes through VGA, and
feeds the bounded callback scanner. It has no source branch and no separate
PS/2 or UART character memory: hardware FIFOs hold Set-2 bytes only until
software pops them, the decoder holds only prefix/modifier state, the stdio
line buffer holds editable ASCII until Enter, and successful conversion copies
the final value into caller-owned program memory.

## Validation And Limits

Hosted Python tests cover normal and extended make/break bytes, Shift ordering,
repeats, unsupported keys, exact packet masks/data, and partial-tap failure
without retry. The C host harness covers event-level alternation, ownership
across `E0` and `E0 F0`, empty/error distinction, source recovery, explicit
clear during a pending event, modifier recovery, and source-free console
projection plus identical default stdio lines from either source. The
`c-smoke` target self-check repeats that equivalence through the real RV32I
image. The `console-demo` level1 SoC test combines malformed PS/2 input,
an attempted UART source change during a PS/2 `E0` event, and alternating
complete PS/2/UART events.

Connected DE10-Lite acceptance separately covers sustained no-retry packet
traffic, complete image loads, and full VGA text-memory overwrite/readback.
The keyboard adapter adds no retry, pacing, terminal mode, or hardware-source
workaround.
