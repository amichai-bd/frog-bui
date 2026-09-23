# 3 Processor design and architectural behavior

## 3.1 ISA versus microarchitecture

An instruction-set architecture (ISA) defines software-visible operations and state. A microarchitecture is the circuit organization that implements them. RV32I uses 32-bit integer registers and a load/store programming model; it does not require a particular pipeline. FROG implements an RV32I-based processor with an explicitly bounded CSR and trap extension. The conformance matrix, decoder and tests define its actual claim. The RISC-V manuals provide background and comparison, not proof that FROG implements every standard behavior. [4], [25], [26]

There are 32 named integer registers. Register x0 reads as zero and ignores writes; the program counter identifies an instruction address. The implementation provides arithmetic, logical operations, comparisons, shifts, branches, jumps and naturally aligned memory accesses. It uses fixed 32-bit instructions and four-byte instruction alignment. Table 3 states the implemented instruction groups precisely enough to distinguish a useful software target from a claim of unrestricted RISC-V compatibility.

:::table isa | Implemented instruction scope, from the decoder and conformance matrix [4].
Group | Instructions / policy
Upper immediates | LUI, AUIPC
Register arithmetic | ADD, SUB, SLL, SLT, SLTU, XOR, SRL, SRA, OR, AND
Immediate arithmetic | ADDI, SLTI, SLTIU, XORI, ORI, ANDI, SLLI, SRLI, SRAI
Control transfer | JAL, JALR, BEQ, BNE, BLT, BGE, BLTU, BGEU
Loads / stores | LB, LBU, LH, LHU, LW; SB, SH, SW
Ordering | FENCE and FENCE.I accepted as instruction-specific no-ops
CSR / return | CSRRW, CSRRS, CSRRC, CSRRWI, CSRRSI, CSRRCI; exact MRET
Unsupported | M/A/F/D/C/V, interrupts, other privilege modes, MMU, caches, atomics
Special limitation | ECALL and EBREAK produce illegal-instruction cause 2

FENCE and FENCE.I retire without an instruction-specific effect in this cacheless, single-hart implementation. Normal counters still progress. The decoder distinguishes legal opcode/funct combinations and rejects malformed R-type, shift-immediate, load/store and SYSTEM encodings. ECALL and EBREAK do not produce their standard environment-call or breakpoint causes here; they enter the existing illegal-instruction path. This explicit limitation is why the report uses “RV32I-based” rather than an unqualified external certification claim. [4]

## 3.2 Five stage responsibilities

Figure 4 shows the implemented stage naming: Fetch Q100H, Decode Q101H, Execute Q102H, Memory Q103H and Writeback Q104H. `rv_cpu` connects these owners. `rv_ctrl` classifies instructions and controls whether payloads advance, wait, redirect or retire. Datapath modules transform values. Separating “what value?” from “may this operation happen?” makes side-effect qualification reviewable. [3]

:::figure pipeline

These are five responsibilities, not five identical full-cycle register boundaries. Fetch and Decode share an architectural cycle. In the portable model, instruction reads are combinational. On the MAX 10 board, the instruction-memory address is captured on a falling edge and its unregistered output becomes available before the next rising boundary. Decode classifies the word, constructs its immediate and captures source-register addresses. Asynchronous register-file reads then have the Q102H Execute cycle. A generic textbook pipeline diagram with five equal boxes would conceal this timing decision. [3], [17]

The register file has two asynchronous read ports and one writeback port. Its implementation uses storage and explicit next-state selection, with x0 enforced independently of stored content. Execute chooses register, immediate, program-counter or zero operands. It performs the selected ALU operation and computes branch conditions and targets. Memory forms the access record; Writeback selects the result, qualifies the destination-register write and publishes the architectural event.

An ordinary addition therefore travels with more than a number. Its instruction, PC, destination index and control record remain associated with the computed result. Losing that association could write a correct sum into the wrong register or attach it to the wrong retirement record. Typed records and stage suffixes make these relationships explicit. Common RTL macros standardize reset and enable behavior, while documented exceptions preserve the coding patterns required for RAM inference, clocking and synchronization.

## 3.3 Forwarding, stalls and replay

A data hazard occurs when an instruction needs a value that an older in-flight instruction has not yet written to the register file. This is a consequence of overlapping pipeline work, not something unique to RISC-V. For example, after `addi x5,x0,7`, the instruction `add x6,x5,x5` must use seven even if x5's stored value is still old. Waiting for every writeback would be correct but would waste opportunities to use an already-computed result.

FROG forwards Q103H and Q104H results into Q102H operand selection. The nearer Q103H producer wins when both match the source register, because it represents the newer value. The comparisons exclude x0. A same-cycle write-to-read bypass in `rv_regfile` also makes its interface coherent when Q104H writes a register being read in Execute. Forwarding and this local bypass overlap deliberately; they protect different interface boundaries. Figure 5 compares an ALU dependency with a load-use dependency. [3]

:::figure hazards

A load's effective address may be known in Q103H while its data is not yet ready to forward. The controller detects a matching nonzero destination and an actually used source register. It holds the consumer in Q102H, holds younger progress and inserts a bubble into Q103H. The consumer is replayed when the returned value can be selected from Q104H. Detecting only register-number equality would be insufficient: an instruction field that is not a source operand must not cause an artificial hazard.

There is a second, less obvious obligation during replay. The consumer may have another operand that was already forwarded from an older producer. While the load completes, that producer can leave the forwarding window. `rv_exe` saves resolved operand fallbacks during the stall, then permits a newly completing load to override the relevant operand. Without that preservation, fixing one dependency could expose a stale value on the other source. This is a concrete example of why directed tests must include multiple producer distances rather than only adjacent additions.

:::code src/rtl/rv_cpu/rv_exe.sv|97|108|A held consumer preserves resolved operands while waiting for a load; exact source excerpt at S.

## 3.4 Branches, traps and committed effects

Branches compare forwarded operands in Execute. JAL uses a PC-relative target; JALR forms a register-relative target and clears bit zero. A taken target must still be four-byte aligned. Because Q100H and Q101H share a cycle, a redirect resolved in Q102H kills exactly one younger wrong-path instruction in the present contract. A load-stalled branch is not allowed to redirect using an unready operand. A flush removes an invalid path; a stall preserves work for later completion. They are not interchangeable controls. [3], [4]

The retirement interface describes committed architectural events. Fetched or decoded work is not automatically committed. Reset, acknowledged debug hold, killed work and flushed instructions must not create valid events. Trap events are represented explicitly, with faulting register and memory effects suppressed. Verification can compare the public event without duplicating internal forwarding timing. Debug halt stops new fetch, allows the required in-flight memory work to drain and then freezes the pipeline. It is a controlled boundary, not an arbitrary clock cut.

A synchronous trap redirects execution after a fault associated with a particular instruction. For a misaligned word load at address x10+1, the implementation records the faulting PC in `mepc`, cause 4 in `mcause` and the bad address in `mtval`; it redirects to aligned `mtvec`. No partial load result may reach its destination. Taken misaligned instruction targets use cause 0; misaligned stores use cause 6; illegal instructions or CSR accesses use cause 2. MRET resumes from aligned `mepc`. [5]

## 3.5 CSR scope and counters

Control and status registers (CSRs) hold machine state outside the general register file. FROG implements identity registers `mvendorid`, `marchid`, `mimpid`, `mhartid` and `misa`; writable `mtvec`, `mcountinhibit`, `mscratch`, `mepc`, `mcause` and `mtval`; two 64-bit counters with low/high halves; read-only counter aliases; and a custom `frog_lfsr` register at 0x7c0. Unlisted addresses and attempted writes to read-only CSRs trap. Identity `misa` reads 0x40000100, but this value does not erase the stated SYSTEM limitations. [5]

The six CSR instructions implement write, set and clear with either a register or a five-bit immediate source. Legal operations return the pre-write value. SET/CLEAR with a zero source reads without writing; using x0 as the destination suppresses the general-register write. `mtvec` and `mepc` force low bits to zero. Only cycle and instruction inhibit bits are retained in `mcountinhibit`. This bounded behavior avoids suggesting a complete privileged machine with interrupt enable stacks, delegation or protection.

`mcycle` increments on every non-reset cycle unless inhibited, including stalls and debug hold. `minstret` increments only for a valid non-trap committed instruction. Read-only `cycle`, `time` and `instret`, with their high halves, expose the corresponding values; `time` is a deterministic cycle alias, not a separate real-time clock. Software may compute interval differences, but must account for low-word wrap and sampling overhead. Reading a 64-bit counter through two 32-bit halves also requires a coherent sampling strategy when rollover is possible.

The custom linear-feedback shift register supplies deterministic evolving state; it is not a true random-number source. It advances each non-reset cycle and coerces a written zero seed to one. FROG does not implement interrupts, vectored trap entry, other privilege levels, PMP, virtual memory, access-fault causes or nested privileged-state management. These exclusions keep the implemented machine understandable while placing clear limits on software portability and on the interpretation of a successful directed test.

## 3.6 How processor decisions were checked

The conformance suite contains eleven readable assembly programs with explicit descriptors. It covers reset, register/immediate arithmetic, upper immediates, control flow, load/store lanes, hazards, wrong-path suppression, illegal encodings, fences and alignment policy. The independent model checks raw instructions and architectural effects. Exact trap-count expectations detect missing or duplicated exceptions. Component tests address cycle-sensitive counter behavior separately. This is substantially stronger than checking that source compiles, but it remains directed evidence rather than exhaustive proof. [4], [19]

The microarchitecture exposes its most consequential assumptions to those tests: forwarding priority, load replay, x0 suppression, aligned redirect, side-effect qualification and retirement ordering. Tests that only confirm a final value can miss a wrong-path store that happens to be overwritten later. Comparing intermediate committed effects and adding targeted peripheral oracles closes some of that gap. Chapter 8 explains the remaining limits and the historical results without promoting a matching CPU trace into a blanket pass for the whole computer.
