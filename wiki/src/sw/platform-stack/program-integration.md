# Program Integration

## TLDR

Named freestanding programs connect to the builder through checked-in software
manifests and, where simulation-first behavior is declared, matching DV
descriptors. Generated CPU and display memories always come from one build.

## Selector Contract

| Selector | Builder integration | DV/board classification |
| --- | --- | --- |
| `c-smoke` | Platform-library sources plus target-side self-checks. | Simulation-first integration contract; Issue #28 executes it. |
| `mmio-basic` | Board MMIO write/readback program and four memory outputs. | Simulation-first level1 contract; later SoC execution observes signature and MMIO effects. |
| `vga-pixel-smoke` | VGA text/font runtime plus custom-glyph program and four memory outputs. | Simulation-first level1 contract; later SoC execution observes signature and VGA effects. |
| `console-demo` | Keyboard/console/VGA runtime plus deterministic callback source. | Simulation-first level1 contract; connected PS/2 input remains Issue #27. |
| `fpga-demo` | Live board-visible MMIO/VGA loop and four memory outputs. | Build-only until DE10-Lite integration, reload, programming, and hardware validation exist. |

`python tools/build/frog_builder.py -software_image -selector <selector>` builds
the declared artifact set. `-dry_run` validates every manifest source, linker
script, memory map, DV software-test descriptor, and output plan without a
toolchain. `-software_image_sim -selector <selector> -dry_run` is registered for
`c-smoke`, `mmio-basic`, `vga-pixel-smoke`, and `console-demo`; it validates
DV/SW wiring and never reports CPU execution.

## Signatures And Observable Effects

The exact signature values and board/display effects are owned by
`wiki/src/sw/programs.md` and mirrored by each software-test descriptor. A
generated manifest records the four MIF paths and input hashes, but signature
observation is a later CPU/SoC test responsibility.

UART/debug loads a complete generated image manifest and is not a CPU console.
The demos do not reinterpret UART or deferred PS/2 registers. `console-demo`
uses only the Issue #25 callback interface so Issue #27 can supply a safe
transport adapter without changing its consumer.

## Validation

`tools.build.test_frog_builder` validates selector, manifest, descriptor,
signature, source, and artifact wiring. Its host C harness executes the three
finite demos against redirected MMIO/text/font memory. Hosted CI installs the
bare-metal RISC-V toolchain and really builds every selector; RTL CPU/SoC and
physical-board execution remain Issues #28 and #31-#35.
