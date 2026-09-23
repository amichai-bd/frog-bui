# 10 Results, limitations and conclusions

## 10.1 Consolidated engineering result

FROG demonstrates a complete explainable computer on FPGA: an RV32I-based CPU executes compiled software, memories retain instructions and state, peripheral queues receive input, and a hardware raster engine displays characters written by software. The host can build, load and inspect applications through a validated packet interface. A bounded BASIC environment adds editing and session-local program storage. The achievement is the connected system and its engineering contracts, rather than a CPU block considered in isolation.

The retained hardware fit shows that this organization fits the selected device with substantial logic capacity remaining and a larger fraction of its block memories allocated. Figure 27 presents the dated values without mixing resource types. Logic elements are FPGA resources, not ASIC gates or standard cells. Registers overlap the logic accounting and must not be added to the logic-element total as if they were an independent area measurement. [18]

:::figure resources

Source-scale statistics provide another view of project scope. At audited revision 82a6afb on September 16, the provenance records 5,166 RTL, 7,758 software and 7,741 verification nonblank physical lines, including comments. RTL counts `.sv/.svh`; software counts `.c/.h/.S/.bas/.ld`; verification counts `.sv/.svh/.py/.S`. Generated memory-map blocks, the generated C map header and curated font data are excluded, along with host tools, board wrappers, JSON descriptors, vendor output and external dependencies. These figures measure a defined source sample, not quality, complexity or human-versus-AI authorship. [1]

## 10.2 Tradeoffs and unresolved limits

The implementation favors explicit boundaries over breadth. Polling and cooperative dispatch keep software control flow visible but require regular service of finite queues. Text-mode graphics reduce CPU work and memory demand but limit display geometry and color flexibility. The bounded CSR/trap implementation supports controlled recovery without a full privileged architecture. BASIC makes rules editable while adding parsing cost and fixed VM state. The historical memory utilization suggests that future capacity planning should consider block geometry, not just unused logic elements.

Confidence is uneven by design and by retained evidence. Directed architectural tests, software tests and board demonstrations answer different questions. The later VGA-oracle failures remain unresolved in the reviewed records. Physical keyboard success is user-reported without raw status values. Positive internal timing coexists with incomplete external-I/O constraints. No exhaustive coverage percentage, formal proof, current-source resource measurement, power measurement or generalized speedup is available. These limits are part of the result rather than qualifications to be removed for appearance.

Table 6 consolidates the main design choices and their consequences. These are engineering interpretations of the implemented boundaries, rather than claims that every alternative was prototyped. The constraints interact: moving more work into software saves specialized logic but increases service-time sensitivity, while adding display storage may consume a resource already more heavily allocated than logic elements.

:::table tradeoffs | Design choices and practical consequences, derived from the implemented contracts.
Choice | Benefit | Cost or follow-up obligation
Text/font display [11] | Small logical display storage and simple character output | Fixed geometry, global colors; concurrent writes are not atomic frames
Polling and cooperative tasks [13], [16] | Explicit control flow and one C stack | Bounded queues require regular service; no preemptive latency guarantee
Separate IMEM/DMEM [6] | Fetch/data separation and inspectable ownership | Host collisions still need arbitration; executable-image replacement must be coordinated
Bounded BASIC VM [15], [16] | Editable rules on the same CPU | Parsing work and fixed capacities; RAM files do not survive reset
Shared host backend [21] | CLI and GUI use the same packet validation | UI success still depends on transport, compatible hardware and correct application state

The retained resource data suggest a concrete planning priority. Adding another large logical memory should be evaluated against M9K geometry and port requirements, even though most logic elements remain available in the historical fit. Likewise, an application that processes input more slowly should be evaluated against queue occupancy and dropped-event behavior before its visual appearance is accepted. These are testable next questions grounded in the present system, not predictions of a measured failure threshold.

## 10.3 Lessons and grounded future work

The most useful lesson is to preserve the chain from intent to observation. An address needs one source of truth; a pipeline event needs a clear validity boundary; a keyboard byte needs framing and event semantics; a graph needs a dated measurement method. The greeting makes that chain concrete because a short user interaction crosses hardware, runtime and tools. AI assistance increased the range of work an agent could help perform, but readable contracts, targeted checks and human acceptance made that work assessable.

Future work should first reproduce and resolve the documented VGA integration-oracle failures, preserving the old failing baseline for comparison. Next, complete board-level timing constraints and retain a current-source compile with explicit source hashes. Physical PS/2 tests should retain status words and, where needed, Clock/Data waveforms with keyboard identity and electrical conditions. A simulator that evaluates concurrent assertions would strengthen assertion evidence; broader randomized and coverage-driven tests should follow explicit risk priorities rather than an invented target percentage.

Durable BASIC storage, richer graphics or interrupts are plausible extensions, but each changes a contract and should begin as a bounded requirement with a testable outcome. The present work already provides a useful platform for studying those decisions. Its strongest conclusion is that a small complete computer can be made understandable across hardware, software and engineering workflow when every claim is tied to an implementation boundary and evidence of the appropriate kind.
