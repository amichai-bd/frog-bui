# 8 Verification, experiments and debugging

## 8.1 A ladder of evidence

Verification asks whether implementation behavior matches its contract. FROG uses several levels because no single test can observe every relevant property. Source checks find structural or configuration drift. Host tests exercise software algorithms. RTL simulation evaluates digital behavior. FPGA compilation checks physical mapping and specified timing. Board observations expose actual interfaces and interaction. These levels complement one another; passing a cheaper level does not silently imply a more expensive one occurred. [19]

The builder distinguishes planned, compiled, simulated and other evidence states. A dry-run may successfully resolve commands and inputs, but executes no simulation or programming. A contract-only validation is excluded from executed-test counts. Reports preserve named tests, selector/image identity, logs, expected markers and failure context. A report-only change can validate its own sources and PDF without asserting that all engineering regressions were rerun.

Regression selection lives in `cfg/ci/dv_regressions.json`. Level 0 contains fast component and architectural checks. Level 1 broadens directed and software-integration evidence; Level 2 adds longer or additional policy cases such as fences and misalignment. Higher levels include lower ones. At snapshot S, issue #39 still owns a separate gating-policy discussion. The report describes the checked-in workflow and cannot import an open PR's scheduling promises into the baseline. [4], [19], [22]

## 8.2 Independent prediction at retirement

Figure 21 shows the lightweight verification environment. A driver expresses test intent through a bus functional model (BFM), which applies protocol-level stimulus. A passive monitor observes the device under test (DUT). A retirement tracker selects valid architectural events. The scoreboard compares those events with predictions and contributes to the environment's end-of-test decision. This resembles Universal Verification Methodology (UVM) responsibilities without requiring the UVM package. [19]

:::figure scoreboard

The CPU model is an instruction-level software predictor, not a literal single-cycle hardware CPU. It owns a separate PC, register file, byte-addressed memory and supported CSR/trap state. It loads the program and decodes the raw instruction at its own PC. DUT decoder outputs, private forwarding choices and private CSR state do not drive its prediction. The observed instruction is compared with the independently selected word rather than used to pull a diverging model back into agreement. [19]

Comparisons include PC, instruction, register-write qualification/index/data, memory effects, CSR pre/new values and trap information. Killed or held pipeline work must not create extra model steps. A missing or duplicated event therefore affects the ordered comparison rather than being hidden by a final-value-only check. The model's abstraction also permits implementation changes: a different forwarding circuit can be correct if it preserves the same architectural events.

Independence has limits. Both model and RTL can share a mistaken interpretation of the intended contract. Directed instruction cases do not exhaust all values, distances or interleavings. Volatile input is an explicit exception: selected peripheral reads adopt publicly retired values and then check subsequent CPU behavior, while separate stimulus/oracles check the peripheral semantics. The instruction model cannot infer asynchronous keyboard timing from architectural state alone. Counter and LFSR timing likewise require cycle-directed checks because cycles continue during stalls and debug hold.

Concurrent assertions are another evidence boundary. The repository documents that ModelSim ASE compiles its assertion syntax but does not evaluate those properties. A passing ASE simulation can establish the procedural check results it actually executed, not execution of every compiled assertion. Source checks and assertion presence remain useful, but the backend's capability must be stated before claiming assertion coverage. [3], [19]

## 8.3 Greeting as a system integration test

The `hello-name` descriptor identifies one software manifest, its four memory images, a 250,000-cycle timeout, an independent commit model and a completion signature. The testbench instantiates two separate SoC harnesses. One receives serialized PS/2 frames; the other receives serialized packet-UART input. Both run the same application image and receive Set-2 events forming Ada. This prevents separate application implementations from hiding a source-dependent input bug. [14], [19]

Before injection, the test waits until the program has reached post-initialization input polling. It then checks the prompt/echo line, the greeting line and 0x48454c4f at the completion location. The UART route must leave the physical PS/2 pins idle. Each environment also performs instruction comparison, and image preparation poisons/checks memory boundaries so stale initialization is less likely to masquerade as a successful image load. A signature alone is necessary but insufficient: all declared oracles must pass.

:::figure integration

Figure 22 deliberately places historical outcomes beside each other. Issue #208's closure reports successful minimal and explicit greeting simulations, with 24,368 and 30,880 reference checks respectively. The later September 7 joystick validation records a `hello-name` run with matching retirement/input checks but 54 failing VGA oracles, and `c-smoke` with two failing VGA checks. These later failures were reproduced in an untouched earlier baseline. The evidence does not support labeling those full selector runs as passing. [10], [14]

This is not a contradiction resolved by choosing the more attractive result. The runs have different dates and contexts. The older closure supports its historical acceptance; the later record establishes an unresolved integration-oracle limitation in the evidence reviewed here. This report does not repair product code or rerun simulation to conceal it. A future engineering issue should reproduce the failures under a pinned simulator/toolchain and resolve whether display behavior, initialization or oracle expectations are responsible before claiming renewed complete integration closure.

## 8.4 Physical records and what they establish

The September 5 UTC greeting recording preserves acknowledged UART key injection and Text Memory readback. It contains Ada and stale Snake cells. Those cells are evidence of the observed screen state and are not edited away to create a cleaner demonstration. The record supports input-through-software and display-memory behavior; it does not prove physical PS/2 reception or an analog VGA waveform. The supplied setup photographs add context but have unknown capture dates and loaded revisions. [1], [24]

The C/BASIC comparison provides another boundary. Its selected arena checkpoint matched byte for byte, and its recorded stress run lasted 180.494 seconds with 309 memory round trips and two virtual machines each completing 881 rounds. The record reports zero target errors and input drops in that run. These are sampled observations, not lifetime reliability, a hard scheduling bound or broad electrical qualification. Host sanitizer tests and physical execution also remain distinct from an RTL simulation that the environment could not run. [15]

Joystick acceptance includes human motion of the stick and button, actual reported register values and software coexistence checks. An agent can inspect readback and send digital events, but cannot physically move the stick. The PS/2 acceptance is weaker in a different way: issue #269 records a user saying the physical test worked, without exact status words or a logic-analyzer trace. These sources justify attributed functional statements with clear limits, not fabricated instrumentation.

:::table evidence_states | Representative retained results and the boundary of each conclusion.
Evidence | Recorded result | What remains outside the result
Issue #208 greeting closure | Minimal 24,368; explicit 30,880 reference checks; accepted greeting | Later VGA failures and current rerun status
7 September joystick validation | hello-name 54 VGA-oracle failures; c-smoke two | Whole selectors are not passing
UART application-input run [10] | 3,059 reference checks, 14 input checks, zero errors | Physical PS/2 and analog VGA
C/BASIC comparison [15] | Matching paused arena; sampled cycle counts | Universal speed ratio or worst case
Quartus report [18] | Successful fit and positive checked timing | Unconstrained external I/O; latest-source fit
Physical PS/2 [20] | User-reported functional success | Exact raw registers, waveform and electrical margin

## 8.5 Debugging case: observing PS/2 clock activity

Issue #269 began with an observability question: did the physical PS/2 clock reach the FPGA at all? An empty software input queue could mean no electrical activity, an incomplete/bad frame, disabled reception or a software consumption problem. Changing the decoder without distinguishing these hypotheses would risk fixing the wrong layer. The focused change added a sticky clock-activity bit to the existing status path. [20]

:::figure diagnostic

The receiver already identifies synchronized falling edges. `PS2_STATUS[11]`, mask 0x00000800, latches their occurrence even when receive is disabled. The existing diagnostics-clear pulse clears the latch. FIFO-valid bit zero separately indicates a complete queued event. Figure 23 explains the diagnostic split: no activity directs attention toward Clock and wiring; activity without a queued event directs attention toward frame/Data behavior; a complete event moves the investigation toward consumption and translation. None of these steps treats a falling edge as proof of a valid frame.

The change preserved pin assignments, external wiring, application LEDs and packet behavior. Its recorded validation includes source/map checks, ModelSim compilation, a PS/2 smoke with frame, activity, MMIO and negative checks, and a builder-owned Quartus compile after correcting the process PATH. The user then reported successful physical keyboard behavior. The issue also records an explicit human-approved exception to independent review. Describing that exception is part of the evidence, not an attempt to retroactively label author approval as independent review.

The lesson is general but grounded: add the smallest observation that separates hypotheses, keep its semantics narrow, and use the result to select the next experiment. A sticky bit is effective because brief events remain visible to slow software inspection. It cannot replace a waveform when timing or electrical integrity is the unresolved question. The report's future work therefore prioritizes retained raw diagnostics and complete external-I/O characterization rather than adding broad claims to a successful anecdote.
