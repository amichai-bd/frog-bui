# SoC Software Integration Tests

## Purpose

SoC integration tests execute generated freestanding software through the real
CPU, memory subsystem, MMIO, VGA, PS/2, and packet-UART boundaries. They are
level1 tests:
component tests own exhaustive protocol corner cases, while this harness proves
that a named image executes and causes its declared public architectural effects.

## Reusable Harness And Ownership

`src/dv/rv_cpu/tb/soc_software_harness.sv` is the sole sanctioned adapter for
SoC image setup. It owns clocks, reset, the CPU/memory-subsystem composition,
host-memory requests, serialized PS/2 pins, the real UART packet
receiver/dispatcher/application-input backend, VGA outputs/status, and the
controlled hierarchy references needed to poison and initialize storage. A
hierarchy rename therefore changes this adapter, not the program-specific test
tops or scoreboards. Deep DUT paths are setup/inspection mechanisms and are
never treated as architectural behavior.

Program-specific tops own only selector intent: signature, timeout, input
sequence, and public observations. `soc_software_tb_pkg.sv` composes the common
environment and contextual scoreboard. `rv_cpu_tb_pkg.sv` owns the independent
architectural model and committed-retire comparison.

## Image Lifecycle

For an ordinary run, the builder builds the checked-in selector manifest and
then validates the generated manifest before invoking ModelSim. A split-host
`-prebuilt` run applies the same validator. It accepts only repository-local
records that name the selector, report success, and match the current selector
manifest, translation units, every public software header, linker script,
canonical memory map, and generated artifact SHA-256. Both paths then:

1. hash the generated image manifest and report that hash in the simulation;
2. read IMEM, DMEM, VGA text, and VGA font binary artifacts from that one build;
3. convert their target-little-endian contents to simulator `$readmemh` files;
4. pass per-region unit counts plus first/last loaded sentinels to the harness;
5. hold reset, poison all four destination memories, direct-load DMEM and both
   VGA memories, and verify their loaded and untouched-poison boundaries;
6. deassert reset only into debug halt, write the exact IMEM image through the
   host port, load the independent model from the same four image files, and
   then enable CPU execution; and
7. after signature completion and debug halt, verify IMEM first/last words and
   the poisoned untouched boundary.

Poisoning prevents a preloaded expected value from creating a pass. Missing,
empty, oversized, stale, substituted, or incorrectly loaded inputs cannot
produce `PASS`; provenance failures stop before simulator launch, and memory
load failures are explicit contextual oracles. Generated files and simulator
libraries remain ignored `workdir/` output.

## Execution And Completion Policy

The descriptor `timeout_cycles` is a positive bounded CPU-clock limit. Every
supported event qualified by `retire_valid_Q104H` steps the independent model
exactly once and compares the complete public retire record. Volatile PS/2 reads
use the actual retired read value in the model; serialized pin stimulus, FIFO
state, malformed-entry recovery, and final public state are checked separately.

Completion occurs only when software writes the descriptor's value to canonical
DMEM offset zero. The harness then halts through the public debug contract and
performs final observations. Source strings, descriptor markers, initial memory,
activity, compile success, or reaching the timeout cannot produce `PASS`.

Dry-run validates the source/descriptor/action plan without output and reports
`planned`. A real action fails when the RISC-V compiler or ModelSim/Questa tools
are unavailable. `RESULT: PASS` is emitted only after signature, retire, image,
and every selector oracle completes with zero errors.
`c-smoke` is also executable: its target-side platform and console-I/O
self-check must reach the passing signature and final public VGA oracles.

## Selector Oracle Contracts

| Selector | Completion | Required program-specific evidence |
| --- | --- | --- |
| `c-smoke` | `0x46524f47` at DMEM offset zero | Cursor/control, formatting, parsing, bounded-line, scan, and PS/2/UART default-stdio equivalence checks complete in target software; final `=0` VGA cells, final-cell clipping safety, and full retire comparison pass. |
| `mmio-basic` | `0x4d4d494f` at DMEM offset zero | LEDR `0x155`, HEX0-HEX5, VGA color, and full retire comparison. |
| `illegal-trap-runtime` | `0x54524150` at DMEM offset zero | Three illegal traps, saved cause/PC/value state, LEDR `3`, and full retire comparison. |
| `vga-pixel-smoke` | `0x56474150` at DMEM offset zero | Text cells, selected custom-glyph rows, placed glyph, color `0xf1`, foreground/background/blank pixels, active-low HSYNC/VSYNC widths, and CPU-domain visible/hblank/vblank status after low-to-high phase anchoring and CDC settling. |
| `console-demo` | `0x434f4e53` at DMEM offset zero | Serialized PS/2 and packet-UART Set-2 input, break-prefix plus parity-error recovery, PS/2 ownership across `E0` while UART is queued, alternating complete events, Caps translation, `FROG CONSOLE` cells, color `0xe0`, cleared error state, disabled receiver, and full retire comparison. |
| `hello-name` / `hello-name-explicit` | `0x48454c4f` at DMEM offset zero | Two independent SoCs run the selected image. Serialized physical PS/2 and packet-UART Set-2 streams both type `Ada`; each must retire cleanly and render exact prompt, echo, and `Hello Ada!` VGA cells. |
| `uart-application-input` | `0x5541494e` at DMEM offset zero | A serialized UART packet reaches the application-input backend and is consumed by one retired UART RX-data MMIO read; retirement advances before, during, and after the packet while debug, host-memory, halt, and reset-PC activity remain zero. |

`vga-display-smoke` and `ps2-keyboard-smoke` remain the fast level0 component
owners. The full VGA/console image tests are level1 integration evidence and do
not replace their protocol coverage.

## Diagnostics And Retained Evidence

Oracle failures include selector, generated-manifest SHA-256, simulation time,
oracle name, and expected/observed detail. Architectural mismatches additionally
include commit index, PC, instruction, register/memory/CSR/trap context. The
builder retains the selector log and generated-image directory; regression
summaries add the exact command, configuration, reason, artifacts, and next
debug surface.

Stable commands are:

```text
python tools/build/frog_builder.py -software_image_sim -selector vga-pixel-smoke
python tools/build/frog_builder.py -software_image_sim -selector console-demo
python tools/build/frog_builder.py -software_image_sim -selector uart-application-input
python tools/build/frog_builder.py -software_image_sim -selector c-smoke
python tools/build/frog_builder.py -software_image_sim -selector hello-name
python tools/build/frog_builder.py -software_image_sim -selector hello-name-explicit
python tools/build/frog_builder.py -software_image_sim -selector <selector> -prebuilt
```

## Evidence Boundary

These tests prove generated-image execution through CPU/memory/MMIO RTL,
committed architectural behavior, serialized digital PS/2 and packet-UART
input, source arbitration, and
selected digital VGA scanout/timing. They do not prove analog video quality, a
physical keyboard/monitor, FPGA timing, MIF reload, programming, or DE10-Lite
behavior.
Those remain builder-owned FPGA and hardware-acceptance evidence.

Connected-board UART reliability remains separate evidence; this simulation
result neither replaces nor weakens that physical acceptance boundary.

## Joystick Digital Boundary

Level0 `mmio-register-smoke` injects tagged ADC responses into
`frog_joystick_sampler`, verifies alternating commands/backpressure and reset,
then drives the resulting `t_fpga_inputs` through `rv_mmio`. It checks zero,
full-scale, midrange, alternating-bit values, independent CPU/host reads,
every nonzero write-lane mask on both read-only registers, and held Q104H data.
It simulates no physical ADC primitive. Run
`python tools/build/frog_builder.py -mmio_smoke`.

The existing `c-smoke` SoC selector injects X=`0xa5a`, Y=`0x5a5`. CPU-executed
public C accessors echo all 12 bits via HEX1..4; host MMIO verifies those echoes
and reads joystick words plus a nonzero byte lane. The retire model recognizes
joystick MMIO as dynamic external input; independent expected-value checks live
in these directed oracles. Run `python tools/build/frog_builder.py
-software_image_sim -selector c-smoke -software_toolchain wsl` on Windows.
The host platform-library harness separately exhausts all 4096 API values.
Analog accuracy and physical orientation require board acceptance.

## Joystick Pushbutton Extension

The level0 MMIO component smoke drives the public active-low button input
through `frog_joystick_button` into the MMIO typed input. Both states, exact
synchronizer plus debounce latency, near-threshold bounce on both edges, reset
while held, every nonzero CPU/host write-lane mask, and held read responses are
checked with immediate executable oracles. An accelerated 8-cycle instance
covers bounce; a separate default instance checks exactly 250000 samples for
both edges. The unchanged ADC sample test runs in the same smoke.

`c-smoke` additionally exercises the public button C accessor with a pressed
input and checks its HEX5 echo. Live host checks cover pressed, released, and a
zero reserved byte. The independent retirement model treats status as dynamic
external input; explicit test oracles independently validate expected values.
