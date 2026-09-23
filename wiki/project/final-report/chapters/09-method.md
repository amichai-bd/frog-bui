# 9 Engineering tools and AI-assisted development

## 9.1 A common builder for people and automation

An engineering tool is useful when its action, inputs and result can be understood reliably. FROG's Python builder provides a common interface for configuration checks, software images, source checks, simulation, regression, FPGA flows, statistics and Wiki generation. Friendly wrappers route to builder-owned actions rather than creating independent tool families. Structured JSON, stable exit status and explicit dry-run behavior let both humans and agents inspect a plan before running expensive or state-changing operations. [21], [23]

The builder does more than shorten command lines. It resolves selectors and source lists, validates the canonical map, checks dependencies and records artifact/report relationships. Its output distinguishes PASS, FAIL and PLANNED, with states such as NOT_RUN and NOT_APPLICABLE retained where appropriate. A concise terminal summary points to detailed logs rather than treating a familiar filename as proof that a log belongs to the current run. This is especially valuable when ignored local output outlives several source revisions.

For this report, command forms were checked through help, source inspection and hardware-free plans. The documented software-image command builds ELF and memory artifacts; the full-compile dry-run plans Quartus work; a UART dry-run constructs exchanges without contacting the board. Existing recordings provide real historical CLI output. Figure 25 uses a selected static command record and the actual launcher source rather than a fabricated terminal success message.

## 9.2 CLI, GUI and Windows entry point

The UART CLI exposes scriptable ping, read/write, burst access, CPU control, image loading and input actions. The GUI adds operation state, board views, game/program selection, keyboard handling and diagnostics. `gui_controller.py` constructs plans and calls `execute_plan_on_transport` in the shared UART backend. Packet encoding, CRC/sequence checking and response validation therefore remain common responsibilities. A graphical button is not a separate protocol implementation that can bypass backend checks. [21]

:::figure gui

Figure 24 is an actual GUI capture from September 18 at source 2465875. It is disconnected, shows CPU state unknown and contains no captured VGA snapshot. Those limitations are part of the image. A disconnected capture establishes interface appearance; it does not demonstrate a successful ping, program load or hardware interaction. The report enlarges relevant regions for print readability while retaining the connection-status information.

On Windows, `run_gui.cmd` locates the repository relative to itself, calls `cfg/bin/frog-uart-gui.cmd`, forwards arguments and preserves the exit code. The wrapper chooses Python, honoring `FROG_PYTHON`, and invokes `tools/uart_ctrl/uart_gui.py`. The server defaults to a loopback address and opens the browser. Python 3 and the tool's `pyserial==3.5` dependency are prerequisites. Serial-driver/transport availability and a programmed compatible FPGA remain separate requirements for actual board use.

The launcher does not contain duplicate loading logic. Its failure path provides a dependency-install command and can pause for a user who started it by double-clicking. This small usability layer matters: a reproducible CLI can coexist with an accessible graphical start without splitting the underlying engineering contract. Starting a local GUI is also distinct from connecting to a UART device; the retained screenshot required only local HTTP reads.

:::figure cli_launcher

## 9.3 Hosted checks and deterministic documentation

The checked-in CI workflow runs on an Ubuntu-hosted runner for portable work. It validates the memory map, source structure, regression descriptors, builder contracts, host software and UART/GUI behavior; it installs a RISC-V toolchain, builds software images and generates the Wiki. FPGA and regression dry-runs in this workflow remain plans. Licensed simulation, Quartus execution and board access belong to the specified local/self-hosted environment. A green hosted run is not a new physical-board test. [22]

The workflow uploads diagnostics and statistics with bounded retention and a generated Wiki review artifact. The Pages workflow handles publication according to repository triggers. Those deterministic event triggers belong to CI configuration, not to an inferred autonomous AI system. At this snapshot the Level 2 gating-policy work is separate and open. The report does not claim scheduled simulation merely because a Level 2 descriptor exists.

Wiki authoring and Wiki building are also different activities. A person or agent can edit Markdown/HTML explanations and update source links. The Wiki generator discovers maintained sources, renders them, validates links/assets and produces a site under `workdir/`. It does not reason about whether a CPU claim is technically true or automatically rewrite documentation after every code change. Review and source-backed validation supply that judgment. The approved overview's Presenter Guides are useful teaching intent, while implementation and recorded experiments support engineering facts. [1], [22]

## 9.4 Human scope, agent work and review

AI assistance was substantial because the project spans RTL, C, Python, verification and documentation. Repository policies give an agent explicit context: read the issue, governing specifications and discipline skill; identify scope and validation; create one focused worktree and correlated branch; make a bounded change; update contracts; run applicable checks; and submit a reviewable pull request. Figure 26 shows this process with human acceptance retained at its decision points. [23]

:::figure workflow

A Git worktree is a separate working directory attached to its own branch in the same repository. It reduces accidental mixing of unrelated edits and lets a reviewer compare a focused diff against a known base. It does not create independent evidence or permission to expand scope. Ordered issues must proceed numerically after the previous merge and closure, unless a documented human-approved exception applies. Approved one-off tasks remain bounded and separately tracked. The report itself follows that separate-task pattern.

Human responsibility includes defining the problem, choosing acceptable tradeoffs, supplying physical observations and deciding whether to accept the result. Agent responsibility includes exposing its changes, commands, failures and uncertainty in a form the human can inspect. CI reruns deterministic checks; review evaluates scope and reasoning beyond those checks. Neither a green local command nor the PR author's approval is independent review. The PS/2 case explicitly waived that requirement through a recorded human exception; the overview merge likewise does not claim a separate independent GitHub review. [1], [20], [23]

The issue and PR record is more reliable than an assumed autonomous workflow. It can show what was requested, which paths changed, which commands ran and what acceptance was reported. It does not support inventing a count of parallel agents, hidden event triggers or productivity speedups. No controlled comparison establishes how long an unaided team would have taken. The defensible conclusion is that AI assisted the recorded engineering process, while validation and acceptance remained explicit responsibilities.

## 9.5 Three focused examples of assistance

The greeting work illustrates cross-layer implementation. Its small public API example required startup, bounded input, output callbacks, serialized stimulus and exact visible/signature oracles. The record identifies a real difficulty: simulated input initially had to be delayed until stdio's initialization had cleared its queues. A later documentation correction refined the readback procedure. These are engineering outcomes with traceable fixes, not simply lines of generated code. [14]

The C/BASIC work illustrates scope control. The interpreter remained freestanding and callback-based; game rules were independently expressed; host tests compared state and expected outcomes; and retained board records measured selected execution work. Keeping the CPU unchanged made the experiment about software representation. AI-assisted coding and investigation could span parser, tests and tools, but acceptance required evidence at each boundary. The resulting cycle sample must not be promoted into an unsupported universal performance claim. [15], [16]

The PS/2 diagnostic illustrates hypothesis-driven debugging. A narrow hardware observation separated “no Clock arrived” from “no valid frame reached software”. Generated map consumers, RTL, tests and documentation were updated together. The report preserves the user-reported physical outcome and the review exception. This case demonstrates both the benefit of an agent capable of coordinated edits and the need for human electrical context and honest evidence labeling. [20]

## 9.6 Attribution and responsible use of assistance

Project-owned integration, CPU/platform RTL, runtime services, tests, tools and application contracts are attributed to the FROG repository record. Git history identifies commits and discussions, but does not establish a reliable per-person percentage of intellectual authorship. This report does not infer individual contributions from account names or line counts. Exact author and institution declarations must come from the submitting humans and their university requirements.

RISC-V defines the external ISA background; Terasic supplies the board; Intel/Altera supplies FPGA tools, memory primitives and ADC IP; GNU supplies compilation/linking tools; Python and its libraries support host utilities. The curated CP437 font and supplied photographs are reused project assets with their recorded provenance. Their underlying authorship is not reassigned to the report writers. Font files for report typography are not redistributed.

This report was prepared with AI assistance for repository research, synthesis of explanations, diagram/build-source creation and document checking. Source inspection, citations, hashes and page review constrain that assistance; they do not make AI an authorizing examiner or an independent reviewer. No signature, supervisor approval, declaration of unaided work or university-specific AI approval is asserted. Human authors remain responsible for confirming the final academic attribution and any required institutional disclosure before submission.
