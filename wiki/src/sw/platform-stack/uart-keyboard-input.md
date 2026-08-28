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
ambiguous, so PS/2 recovery clears its FIFO and sticky errors before decoding
continues. An accepted UART `APPLICATION_INPUT` packet is atomic. Consequently,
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

The older `application-input` and `interactive-input` commands remain raw-byte
interfaces for programs such as `fpga-demo`; their behavior is unchanged.

## Validation And Limits

Hosted Python tests cover normal and extended make/break bytes, Shift ordering,
repeats, unsupported keys, exact packet masks/data, and partial-tap failure
without retry. The C host harness covers event-level alternation, ownership
across `E0` and `E0 F0`, empty/error distinction, source recovery, explicit
clear during a pending event, modifier recovery, and source-free console
projection. The `console-demo` level1 SoC test combines malformed PS/2 input,
an attempted UART source change during a PS/2 `E0` event, and alternating
complete PS/2/UART events.

Issue #164 remains the separate physical UART reliability blocker. Simulation,
host, and packet-contract success do not claim reliable DE10-Lite UART keyboard
acceptance while that issue remains open. Issue #180 adds no retry, pacing,
terminal mode, or other workaround for it.
