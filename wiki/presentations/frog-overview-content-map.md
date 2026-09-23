# Overview content map and mentor-feedback checklist

Issue #274 refines the merged PR #273 presentation at baseline
`4261cd4e25f0ed9685a068f5d381d78727bcbf02`, inspected 23 September 2026.
The 30-slide route retains its dark/green visual language, source previews,
physical images, original recordings and useful mechanisms. This is the English
synchronization interface; no private speaking script is required or produced.

The [slide manifest](https://github.com/amichai-bd/frog-bui/blob/main/wiki/presentations/assets/frog-overview-slides.json) supplies numbers, semantic
IDs, exact titles, old-slide references, takeaways, timing, sources and popup/demo
anchors. The titles/order follow the supplied alignment plan without deviation.
Numeric `#slide-N` URLs now address the new route and canonicalize to semantic
hashes; they do not preserve obsolete rehearsal numbering. The index, guides,
progress and counters use the same 30-slide route.

## Old-to-new map

The old numbers refer to the 45-slide rehearsal baseline. Several references
contribute optional context, not their entire old canvas. The total is **44:15**,
including selected interactions, BASIC, GUI and Wiki transitions. Slides 3–5
have two minutes in total. Optional questions replace material or follow the talk.

| New | Stable ID / exact title | Old slides | Planned time |
| --- | --- | --- | --- |
| 01 | `overview` — FROG System Overview | 1, 2, 44, 45 | 1:40 |
| 02 | `whole-system` — FROG: Hardware and Software Together | 3, 24 | 1:40 |
| 03 | `isa` — ISA: The Language Between Software and the CPU | 4 | 0:40 |
| 04 | `pipeline` — The FROG 5-Stage Pipeline | 5 | 0:45 |
| 05 | `hazards` — Pipeline Hazards | 6 | 0:35 |
| 06 | `traps` — Traps and CSR State | 7 | 1:05 |
| 07 | `mmio` — Memory Map and MMIO | 8, 19 | 1:20 |
| 08 | `uart` — UART: Host Access to FROG | 9, 10 | 1:20 |
| 09 | `ps2-hardware` — Physical PS/2 Input: From Bits to FIFO | 12, 13 | 1:00 |
| 10 | `keyboard-driver` — Keyboard Driver: From Set-2 to Characters | 11 | 1:10 |
| 11 | `joystick` — Joystick: Physical Movement to C | 14 | 1:00 |
| 12 | `vga-indirection` — VGA Indirection: Text Memory and Font Memory | 15 | 1:05 |
| 13 | `vga-scanout` — VGA Scanout and Refresh Timing | 16, 26 | 2:00 |
| 14 | `c-build` — From C Source to RISC-V Instructions | 17 | 1:05 |
| 15 | `startup` — C Runtime Startup: From Reset to main() | 18 | 1:10 |
| 16 | `stdio-output` — FROG STDIO Output: From frog_printf() to VGA | 20 | 1:30 |
| 17 | `stdio-input` — FROG STDIO Input: From Keyboard to scanf | 21 | 1:45 |
| 18 | `counters` — Cycle and Instruction Counters | 22 | 0:50 |
| 19 | `c-basic` — One CPU, Two Execution Models: C and BASIC | 23 | 3:50 |
| 20 | `program-load` — Programming the FPGA vs Loading Software | 27 | 1:25 |
| 21 | `verification-evidence` — Verification: Tests, Simulation and Board Evidence | 28, 30, 31 | 1:30 |
| 22 | `reference-model` — CPU Verification: Hardware vs Reference Model | 29 | 1:10 |
| 23 | `footprint` — Project Footprint: Source Code and FPGA Resources | 25, 42, 43 | 1:35 |
| 24 | `control-tools` — FROG Control Tools: CLI and GUI | 34, 35 | 3:50 |
| 25 | `repo-builder` — Repository Structure and the FROG Builder | 32, 33 | 1:20 |
| 26 | `ci` — CI: Automated Checks Before Merge | 36 | 1:05 |
| 27 | `wiki` — Wiki: Documentation Built and Published Automatically | 37 | 2:00 |
| 28 | `ai-context` — Working with AI Agents: Scope, Context and Skills | 38 | 1:15 |
| 29 | `ai-workflow` — Our AI Workflow: Human Gates and Agent Feedback Loops | 39, 40 | 2:30 |
| 30 | `closing` — FROG Project Summary: Built, Demonstrated and Learned | 44, 45 | 1:05 |

## Explicit requests implemented

- Exactly 30 specified titles and stable IDs; English/LTR main slides, guides,
  popups, captions, accessibility text and supporting material.
- Capability-led opening and closing; editable BASIC and compiled Snake remain
  source-backed examples. Historical text is visibly separate from slide headings.
- One complete system diagram and one logical map; physical PS/2 reception stays
  separate from the CPU Keyboard Driver. UART begins with useful host operations.
- Raster stepping and verified refresh timing share slide 13. Startup, output
  cursor ownership, bounded scanf, echo and counters retain focused explanations.
- Source-size and FPGA-resource tabs keep original dates, values and revisions.
- The real GUI, launcher and CLI share slide 24. The [three-tab run-sheet](frog-overview-demo-run-sheet.md)
  specifies preparation, supported actions, expected observations and fallbacks.
- Nine workflow stages, autonomous-agent scope, human gates and three selectable
  return paths use GitHub/PR terminology. The optional #269 story is diagnostic.
- Every main slide has one four-tab English guide. Most main explanations use
  40–80 words; optional source/Q&A detail and operator cues remain separate.

## Editorial consolidation choices

- Slide 4 retains its title, subtitle and five implementation popups; the presenter
  requested the supplied pipeline screenshot in place of the stage-card drawing.
  Its byte-preserved image and provenance are maintained alongside the other
  curated assets; current RTL remains the authority for timing and connectivity.
- The hazard steps, printf journey, character lookup, raster, C/BASIC comparison,
  reference-model comparison and original replay player remain.
- Board-top/QSF/SDC, wiring, launcher, RAM allocation and detailed evidence moved
  into contextual previews. The old full greeting trace is optional supporting
  evidence; it is not another main closing walkthrough.
- Four main-route replay locations accompany C build, scanf, BASIC and Builder.
  All five original recordings remain reachable, including nested evidence views.
- The opening renders selected original BASIC frame 50 as HTML text. Its source,
  omitted rows and full recording are disclosed; it is not a new hardware capture.
- Navigation is local to this overview so semantic hashes and nested layers do
  not change the other eight current gallery entries or their language contracts.

## Source-verified reconciliation

| Topic | Verified implementation and limit |
| --- | --- |
| IMEM and MMIO | `rv_ls.sv` permits CPU fetch and read-only data loads from IMEM; core stores are rejected. `rv_memory_subsystem.sv` handles the separate host path. Text/Font RAM are distinct targets, not ordinary MMIO registers. |
| UART | `rv_uart_host_ctrl.sv` requires halt acknowledgement for reset-PC. Ordinary memory operations have permission/arbitration checks; CLI load-image explicitly halts, writes, resets and resumes. Input packets queue events instead of issuing host-memory writes. |
| GUI capture | `gui_controller.py` reads display RAM without automatically halting. It records prior CPU state and only labels exact raster when halted; a running snapshot can mix state. |
| PS/2 | `ps2_keyboard_rx.sv` synchronizes pins into the system clock, collects eight data bits, then reports completed bytes with parity/frame flags. The FIFO has eight entries in the same clock domain. Software owns Set-2 and modifiers; release of A sends F0 then 1C. |
| Electrical details | The maintained PS/2 setup documents compatible 3.3 V signaling, shared ground and signal pull-ups. Supplied photos show context, not component values or proof that any keyboard is safe. |
| Joystick | Board ADC IP supplies channel-tagged 12-bit X/Y samples; the digital button is a separate input. Hardware source and the C accessor have separate previews. |
| VGA | 50 MHz reference divided by two supplies the 25 MHz CPU/pixel clock. 800 × 525 total positions give 59.5238095 Hz. Glyph coordinates use x>>3, y>>4 and within-glyph bits; sync/visibility are aligned with RAM latency. |
| STDIO | `stdio.c` owns the input callback and echo. `console_io.c` validates format, collects the bounded line, then parses into capacity-aware destinations. Enter terminates input; NUL terminates the stored C string. Cursor state is software state. |
| Traps | Startup installs the supported trap entry. The weak startup entry loops; linked trap code may call a handler and mret. The default C handler skips one instruction. None establishes general fault recovery. |
| BASIC | Manifests and `basic_computer.c` support NEW, EDIT, SAVE, OPEN, FILES and RUN. Four file slots are in session RAM; no persistent filesystem, RTOS, Doom or asynchronous-interrupt claim is made. |
| Documentation | `pages.yml` builds/publishes on main push or manual dispatch. Human/AI authoring is separate from deterministic generation; no automatic AI-documentation trigger is configured. |
| Review | Configured CI is deterministic. AI-assisted review is requested work, not an automatic job in the inspected CI workflow. Human approval and merge authorization remain separate gates. |

## Historical measurements retained

Source count: 5,166 RTL, 7,758 software and 7,741 DV nonblank physical lines,
including comments, measured 16 September at `82a6afb`. Generated memory-map
blocks/header and curated font data are excluded. The unchanged source corpus
is checked by `OverviewEvidenceTests.test_source_statistics_snapshot`; this
does not redate the historical measurement.

Fit report: 7 September 2026, source-match attribution `33ea8f1`, 8,115/49,760
logic elements, 136/182 M9K blocks and 3,089 registers. Report source matching is
not an embedded commit SHA. Logical bits and allocated block bits remain
distinct. External I/O was not fully constrained. Complete filters, report
hashes and provenance remain in [the evidence manifest](https://github.com/amichai-bd/frog-bui/blob/main/wiki/presentations/assets/frog-overview-provenance.json).

## Unresolved inputs and honest limits

- The brief references an English workflow image, but no such image was supplied
  in this task. The editable visual follows its explicit nine-stage/three-loop
  textual specification. No claim of inspecting the missing image is made.
- No hardware connection, programming, image load, RAM/file write or physical
  test was performed for this revision. The run-sheet is a prepared operator
  plan. The actual serial endpoint must be selected on the presentation machine.
- Historical Ada content, stale cells, timestamps and evidence bytes are retained.
  Editable teaching examples use Adi. No new success output is invented.
- #269 demonstrates a sticky clock-activity diagnostic and a separate human
  report, not a proven root-cause fix. The claim remains optional and bounded.
- The earlier 50 MHz timing-difficulty account remains presenter-supplied context
  in its optional explanation, without an independently verified timing report.
- No title, order or measurement-contract deviation was required. Visual and
  executable validation outcomes belong in the issue/PR handoff, not an assumed
  hardware-success statement.
