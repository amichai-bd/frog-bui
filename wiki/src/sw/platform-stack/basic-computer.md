# FROG BASIC Computer

The `basic-computer` image turns FROG into a self-contained, volatile BASIC
computer: enter source with the keyboard, edit numbered lines, save to RAM,
reopen and run without rebuilding the C interpreter. It is a small firmware
shell and cooperative runtime, not Linux, a preemptive RTOS or a persistent disk.

Presentation: [FROG BASIC Computer: Edit, Save, Run](../../../presentations/frog-basic-computer.html).
The [BASIC runtime](basic-runtime.md) owns language semantics; the
[execution-model comparison](snake-execution-models.md) explains C versus BASIC.

## Software And Hardware Stack

1. Physical PS/2 serial frames are sampled and assembled into scan-code bytes
   by the existing hardware receiver. Its FIFO crosses the hardware/software
   boundary. Host UART application-input commands supply Set-2 bytes to that
   same input path; BASIC never knows their transport.
2. C polls the keyboard FIFO and translates scan-code make/break sequences to
   keyboard events, then characters. No new interrupt or RTL is introduced.
3. The shell routes characters to its command buffer. Enter executes a shell
   command or inserts/replaces a numbered source line. Backspace edits; Escape
   stops BASIC and returns to the editor.
4. `RUN` indexes the editor's numbered source in one `basic_vm`. The interpreter
   parses that RAM text on the FROG CPU; the host does not execute the program.
5. Cooperative input, interpreter and display tasks share one C stack. Each
   interpreter slice executes at most 16 statements. WAIT uses a cycle-derived
   millisecond deadline; keyboard polling continues while waiting.
6. C display callbacks update a 2,400-byte shadow screen, copied to VGA text RAM
   when dirty. VGA hardware reads text and font memory to drive the monitor.
   UART can independently read all 2,400 text bytes while the CPU runs.

`crt0`, linker, memory map, MMIO and input/display libraries remain unchanged.
The millisecond conversion assumes the established 25 MHz CPU clock. Counters
are unsigned; elapsed-time/deadline tests cover rollover, not unbounded stalls.

## Editor And RAM Files

| Command | Behavior |
| --- | --- |
| `NEW name` | Create an empty editor buffer; does not allocate a file until SAVE |
| `10 PRINT "HELLO"` | Insert or replace line 10, keeping numeric order |
| `10` | Delete line 10 |
| `LIST [line]` | Show source beginning at that label |
| `EDIT line` | Recall the complete line into the command prompt |
| `SAVE [name]` | Copy the editor into one of four RAM file slots |
| `OPEN name` | Copy a saved file into the editor |
| `FILES` | Show the RAM directory |
| `DELETE name` | Remove a saved file; an open copy becomes dirty |
| `RUN` | Execute the current editor, including unsaved edits |
| `HELP` | Show commands and limits |

NEW/OPEN refuse to discard dirty edits. `NEW!`/`OPEN!` explicitly discard them.
SAVE refuses to overwrite a different existing name; `SAVE!` permits it. Saving
the current file is ordinary SAVE. Names are case-insensitive, stored uppercase,
1-12 letters/digits or `.`, `_`, `-`. There are no directories or file handles.
The editor and saved file are separate copies. Reset, power loss, or loading a
new image destroys all RAM files. SAVE is not persistence.

During execution, normal characters enter a 63-character usable ring for
`KEY()`. A full ring drops new characters and increments a counter. Escape is
handled before the ring, so it remains an out-of-band stop. STOP is a shell
command, not a command parsed while a BASIC program is running.

## Application Services

- `PRINT` writes one literal or integer, followed by a newline; output scrolls.
- `WAIT 0..60000` returns to the dispatcher until its deadline; WAIT 0 yields
  for at least one millisecond. This is not a hard real-time guarantee.
- `DRAW x,y,glyph` accepts x=0..79, y=0..22, mapping to VGA rows 3..25.
  Out-of-range drawing is ignored. Glyphs use the existing CP437 font.
- `STATUS score,phase` updates the status row.
- `PEEK`/`POKE` access only a 256-byte application scratch area, not physical
  memory or MMIO. Out-of-range PEEK returns -1; POKE reports a VM error.
- RUN resets VM variables/array and queued keys; scratch bytes belong to the
  computer session and persist across runs until computer initialization.

These callbacks restrict BASIC access by software convention. There is no MMU,
process isolation, privilege separation or protection from a defect in C.

## Allocated Capacity And Failures

Fresh RV32 build, 5 September 2026:

| Allocation | Bytes | Meaning |
| --- | ---: | --- |
| IMEM `.text` | 16,804 / 65,536 | Firmware code/read-only constants |
| DMEM `.data` + `.bss` | 26,872 / 65,536 | Statically reserved, even when files are empty |
| Stack reservation | 4,096 | Linker allowance, not measured high-water usage |
| Static data + stack reservation | 30,968 | Leaves 34,568 bytes unreserved DMEM |
| Four file source buffers | 16,384 | Each includes one NUL byte: 16,380 usable total |
| Editor source buffer | 4,096 | 4,095 source bytes, separate from saved copies |
| VM, included in static data | 3,236 | 26 integer variables, 256 integers, 256 line pointers/labels and state |
| Shadow screen, included in static data | 2,400 | Distinct from VGA text memory |
| VGA text / font regions | 2,400 / 4,096 | Separate mapped hardware memories |

Do not sum the component rows again into static data. Debug sections in ELF are
host metadata, not target RAM. No heap allocator is used.

| Limit | Visible result |
| --- | --- |
| Fifth saved name | `RAM DIRECTORY FULL - DELETE A FILE` |
| Source insertion exceeds 4,095 bytes | `EDITOR FULL - LINE NOT CHANGED` |
| New 257th source line | `256 LINE LIMIT - LINE NOT CHANGED` |
| More than 75 typed characters | `INPUT LINE FULL`; extra characters ignored |
| Invalid label | `LINE NUMBER MUST BE 0..65535` |
| Invalid runtime syntax/bounds | `ERROR AT BASIC LINE n`; return to prompt |

The narrow source pane marks long displayed lines with `>`; EDIT recalls the
complete stored line. The capacities are fixed allocations, not live heap usage.

## Reproduce

```text
python tools/build/basic_experiment.py test
python tools/build/frog_builder.py -software_image -selector basic-computer -software_toolchain wsl
python tools/build/basic_computer_board.py --port COM4 --dry-run
python tools/build/basic_computer_board.py --port COM4
```

Omit `-software_toolchain wsl` on a native RISC-V-toolchain host. Replace COM4
with the explicitly selected board port. The final command loads firmware and
**replaces existing program/data RAM and all RAM files**, then types the full
acceptance sequence through UART keyboard events. It does not inject BASIC text
directly into RAM. The board must already have the compatible 25 MHz FROG design.

Non-reloading interaction:

```text
python tools/build/basic_computer_board.py --port COM4 --screen-only
python tools/build/basic_computer_board.py --port COM4 --command "FILES"
python tools/build/basic_computer_board.py --port COM4 --key escape
```

## Validation Evidence

Host ASAN/UBSAN tests cover dirty/overwrite guards, capacity, line deletion and
recall, PRINT/WAIT/KEY, infinite-loop escape, error recovery, 10,000 independently
modeled editor mutations and deadline rollover. The image builds through the
canonical builder; CI includes its build and host harness.

Fresh FPGA acceptance: 74 commands, 20 full-screen reads, additional signed STATUS and absent-line deletion checks, and
zero dropped characters. HELLO prints text and 42; EDIT/SAVE/OPEN/RUN changes its
output. CHASE is typed, saved, reopened, run and moved to score 1. Escape stops
an infinite loop and a 60-second WAIT. A malformed line reports its BASIC label
and is repaired through the editor. Final directory contains HELLO and CHASE.

Questa execution is separately blocked by the Windows Terminal Services license
restriction; this is host and physical FPGA evidence, not a fresh RTL simulation
claim. No new synthesis is needed for unchanged hardware. Raw captures, image
artifacts and reports stay ignored under `workdir/basic/`; curated diffable
screen/font JS is presentation source, not a generated binary build artifact.

## Editable Classic Games

`src/sw/assets/basic-games/` contains standalone numbered BASIC programs for the
computer. These differ from the earlier C/BASIC comparison Snake: they use the
computer's canvas, keyboard and WAIT services and fit its editor limits.

| RAM file | Source bytes | Lines | Controls and rules |
| --- | ---: | ---: | --- |
| SNAKE | 1,919 | 100 | Space starts; WASD turns; food grows a ring-buffer body; walls/body end the run |
| PONG | 1,394 | 75 | Solo paddle game; Space starts, A/D moves; three lives; score on paddle returns |
| BREAKOUT | 2,037 | 107 | Space starts, A/D moves; 27 bricks, three lives, score per brick |

Escape always returns to the editor. OPEN/EDIT/SAVE/RUN works on these games
just like HELLO. WAIT regulates updates; the host does not calculate game state.
Host acceptance includes directed final-life and final-brick fixtures; those are
not claims of a complete physical-board victory.

The three games occupy 5,350 source bytes. With the 48-byte HELLO example they
use all four slots but only 5,398 / 16,380 usable saved-source bytes (33.0%).
The currently opened SNAKE editor separately holds 1,919 bytes. All buffers were
already reserved, so the firmware's static allocation does not grow when saved
source grows. A fifth name still fails even when total unused bytes are large.

### Keyboard Installation And Live Acceptance

After building and running the computer acceptance above:

```text
python tools/build/basic_games_board.py install --port COM4 --replace CHASE --dry-run
python tools/build/basic_games_board.py install --port COM4 --replace CHASE
python tools/build/basic_games_board.py test --port COM4
```

The installer never reloads firmware. It refuses dirty/running sessions and
existing game names. It backs up all RAM file contents under a timestamped
`workdir/basic/games/` folder before explicitly deleting CHASE to free its slot.
Omit `--replace CHASE` when enough slots are already free. It types each source
line as Set-2 keyboard events, saves through the shell, then compares the saved
RAM sources byte-for-byte. The test reads complete VGA screens and supplies
live keyboard moves, then leaves SNAKE waiting for Space.

The backup reader intentionally uses a private RV32 structure layout, pinned
to the reviewed image SHA-256 `74ee9c14b258ed34a13ca1cac5895e98de08612df8ef0f2844111fba38018219`.
It compares the entire running IMEM with the local image before reading that
layout. A different compiler/firmware image safely refuses this specialized
automation; it does not prevent ordinary keyboard editing or running games.
Do not update the hash without revalidating offsets against the RV32 structure.
This is not a general stable host file API.

The published-image installation was repeated after the signed-STATUS editor
fix: 290 keyboard commands stored all three sources exactly, retained HELLO,
and reported zero input drops. The private structure header and its RV32 base
(`computer` symbol) did not change; the hash was revalidated against the rebuilt
16,804-byte-text firmware. The full game host suite passes with ASAN/UBSAN.
The Pong test predicts the first serve's landing column from the complete ready
screen and its down/right serve rule. Chasing current ball position once per
UART screen was too late and correctly failed an earlier acceptance attempt.
