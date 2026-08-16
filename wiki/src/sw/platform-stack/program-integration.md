# Program Integration

Named freestanding programs connect to the builder through checked-in software
manifests and, where simulation-first behavior is declared, matching DV
descriptors. Generated CPU and display memories always come from one build.

## Selector Contract

| Selector | Builder integration | DV/board classification |
| --- | --- | --- |
| `c-smoke` | Platform-library sources plus target-side self-checks. | Simulation-first integration contract; executable SoC coverage may extend to it later. |
| `mmio-basic` | Board MMIO write/readback program and four memory outputs. | Executable level1 SoC test observes the signature and MMIO effects. |
| `vga-pixel-smoke` | VGA text/font runtime plus custom-glyph program and four memory outputs. | Simulation-first level1 contract; later SoC execution observes signature and VGA effects. |
| `console-demo` | Keyboard/console/VGA runtime plus deterministic callback source. | Simulation-first level1 contract; the implemented PS2 callback is available to later CPU/board consumers without making this demo nondeterministic. |
| `fpga-demo` | Live board-visible VGA question plus LEDR wait/answer-ready/done handshake and four memory outputs. | Build-contract evidence remains hosted; a board operator may use the implemented UART halt/write/resume path to exercise the handshake without adding CPU-visible UART semantics. |

`python tools/build/frog_builder.py -software_image -selector <selector>` builds
the declared artifact set. `-dry_run` validates every manifest source, linker
script, memory map, DV software-test descriptor, and output plan without a
toolchain. `-software_image_sim -selector <selector> -dry_run` is registered for
`c-smoke`, `mmio-basic`, `vga-pixel-smoke`, and `console-demo`. Dry-run validates
DV/SW wiring and reports planned. Non-dry `mmio-basic` builds and executes the
image; the other registered selectors remain explicit contract-only checks.

## Signatures And Observable Effects

The exact signature values and board/display effects are owned by
`wiki/src/sw/programs.md` and mirrored by each software-test descriptor. A
generated manifest records the four MIF paths and input hashes. The
`mmio-basic` SoC test observes its declared signature and effects; selectors
without an executable test retain that later-test responsibility.

UART/debug loads a complete generated image manifest and is not a CPU console.
The demos do not reinterpret UART or PS2 registers. The `fpga-demo` host uses
debug writes only while the CPU is halted: four answer bytes go to VGA row 10,
column 40, then LEDR value `2` releases the software polling loop after resume.
`console-demo` intentionally keeps its deterministic Issue #25 callback stream.
Issue #27 supplies the state-aware `frog_ps2_scancode_source` (with
`frog_console_input_t` context) and `frog_console_input_poll_ps2` for connected
consumers without changing that selector or claiming CPU/board execution.

## Validation

`tools.build.test_frog_builder` validates selector, manifest, descriptor,
signature, source, and artifact wiring. Its host C harness executes the three
finite demos against redirected MMIO/text/font memory. Hosted CI installs the
bare-metal RISC-V toolchain and really builds every selector. A self-hosted
simulator executes `mmio-basic`; physical-board execution remains #31-#35.
