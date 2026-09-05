# Snake Execution Models: Compiled C And Interpreted BASIC

This comparison runs equivalent game rules on the same FROG CPU with shared
keyboard, VGA and cooperative services. The C version implements rules directly;
the BASIC version executes numbered source through the [BASIC runtime](basic-runtime.md).
The interpreter never calls the native game's step function. Neither image
changes RTL, startup or the linker. Separate images clarify the experiment;
memory exhaustion is not the reason for using two images.

## Sources And Contracts

- `src/sw/runtime/snake_compare_c.c`: compiled rules and caller-owned game state.
- `src/sw/assets/snake.bas`: independent BASIC rules, including food selection.
- `src/sw/runtime/snake_platform.c`: keyboard, bounded game task, heartbeat and VGA.
- `src/sw/runtime/snake_native_main.c` and `snake_basic_main.c`: engine adapters.
- `src/sw/runtime/basic_stress_main.c`: two VM instances, CSR/trap and live host-access stress.

The arena is 44x21 including walls; initial head (12,10), length four, maximum
length 96. WASD steers, Enter starts, P pauses, R resets and Q stops. Reversal
is rejected; collision includes walls/body, excluding a tail cell vacated in
the current nongrowing move. Food uses a deterministic eight-position table,
rejects occupied cells and scans for another free cell when necessary.

The CPU always fetches RISC-V instructions from IMEM. BASIC source is initialized
DMEM, indexed by the C interpreter, and parsed during execution. In this image,
F and M are initialized to the food-table and scratch addresses. Application
PEEK accepts food, scratch and visible VGA text; POKE accepts scratch/VGA only.
Those callback permissions are application policy, not arbitrary memory access
granted by the interpreter. No MMIO or firmware write is permitted by this image.

The input task consumes up to eight events per dispatch. Its 32-slot character
ring holds 31 usable characters and drops/counts new input if full. Physical
PS2 and UART-injected Set-2 records use the shared keyboard abstraction; board
tests here use UART, not a physical PS2 keyboard. The game task executes one
native tick or at most 16 BASIC statements; YIELD ends a BASIC game tick.
The cycle counter schedules movement every 250 ms horizontally, 500 ms
vertically at 25 MHz. Input and heartbeat keep running while the game waits.
This is not a preemptive RTOS or a hard scheduling guarantee.

## Build And Host Tests

```powershell
python tools/build/basic_runtime.py test
python tools/build/basic_experiment.py test
python tools/build/basic_experiment.py build
```

The helper explicitly generates `workdir/basic/snake_basic_source.c` from the
checked-in BASIC source before invoking the canonical builder for snake-native,
snake-basic and basic-stress. All generated images remain ignored. If invoking
the builder directly for snake-basic, first run `basic_experiment.py prepare`;
the manifest intentionally requires that generated input. Windows uses WSL's
RISC-V compiler; Linux uses the normal native toolchain. `--dry-run` prints the
helper's intent without generating files or touching hardware.

Host ASan/UBSan tests execute 1000039 paired state/arena comparisons, alongside
directed expected outcomes for growth, reversal, tail/body collision, pause,
wall death, reset and quit. They also cover the 95/96 segment boundary. The
standalone runtime suite owns generic interpreter coverage; comparison tests
retain relevant syntax regressions as additional application integration checks.
Hosted CI runs the comparison and builds all three images.

## FPGA Procedure And Evidence

These commands **replace the running program and reset its RAM session**.
Select the actual port, preserve any wanted files and close competing UART clients:

```powershell
python tools/build/basic_experiment_board.py --port COM4 --dry-run
python tools/build/basic_experiment_board.py --port COM4
python tools/build/basic_stress_board.py --port COM4 --seconds 180
python tools/build/basic_experiment_report.py
```

The board helper uses acknowledged `load-image`, then Set-2 keyboard injection
and live screen/telemetry reads. It runs both images through start, up/left turns,
food, pause with continuing heartbeat, wall collision, quit and restart. Paused
arena bytes must match between images. The stress helper checks 1 KiB DMEM
round trips with CPU acknowledgments, disjoint VGA host/CPU ownership, ordered
keyboard consumption, two VM checksums/progress, CSR/trap self-tests and natural
mcycle low-word rollover for runs of at least 180 seconds.

Fresh comparison acceptance on 2026-09-05 passed on COM4 at 1 Mbaud. Both images
reached score 1 and produced identical arena bytes; no software queue overflow
or interpreter error occurred. Complete screen reads took approximately 149-158 ms.
UART screenshots are sequential memory readbacks, not atomic frames or photographs.

The fresh 180.494-second stress run passed 309 memory round trips (316416 bytes
in each direction), 309 full-screen reads, 98880 VGA bytes written and 309
ordered characters consumed. Both VMs completed 881 rounds; target errors and
input drops were zero. The cycle high word advanced naturally. The observed
maximum VM slice was 39784 cycles; full-screen reads ranged from 148.0 to
163.4 ms. These are sampled-run observations, not worst-case bounds.

| Build / measured item | Native C | BASIC |
| --- | ---: | ---: |
| IMEM text and constants | 7408 bytes | 10340 bytes |
| Initialized DMEM | 20 bytes | 2704 bytes |
| BSS | 1268 bytes | 3672 bytes |
| Reserved stack | 4096 bytes | 4096 bytes |
| Total static DMEM plus stack | 5384 bytes | 10472 bytes |
| One sampled move: cycles | 322 | 148884 |
| Same sample: retired instructions | 257 | 114317 |
| Active time at 25 MHz | 12.88 us | 5.96 ms |

Cycle/instruction counters surround game work, summed across interpreter slices;
input/heartbeat and waiting are excluded. The approximately 462x sampled cycle
ratio is neither a general interpreter slowdown nor a worst-case guarantee.
Both images use a separate 4096-byte font. Stack peak remains unmeasured.

The [presentation](../../../presentations/frog-snake-execution-models.html)
teaches representation, runtime cost and validation. Its curated screen/font data is
diffable documentation source in assets/frog-snake-evidence.js, rendered from
the completed board readbacks and corresponding image font. Raw reports, captures, generated evidence.js,
ELF/MIF/SOF and simulator outputs remain ignored under workdir/. This explicitly
promotes only the reviewed presentation illustrations, not raw build output.

No new RTL simulation is claimed. Questa runtime currently rejects this Windows
Terminal Services session's license; host C tests and real FPGA execution are
separate evidence. No physical PS2 wiring, full RTOS, memory protection or
complete RISC-V conformance claim follows from these tests.

Governing: [software BKM](../BKM-sw.md), [platform libraries](platform-libraries.md),
[CSR and traps](csr-and-traps.md), [software image artifacts](software-image-artifacts.md).
