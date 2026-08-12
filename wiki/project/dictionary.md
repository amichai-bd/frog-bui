# FROG Project Dictionary

## TLDR

This page is a plain-language dictionary for the words and acronyms used across
the FROG project. Each entry gives a subject, a term, and a short explanation.

Use this page when a project issue, specification, source file, build command,
or review mentions an unfamiliar term. The explanation here is an introduction;
the owning specification or source remains authoritative for exact behavior.

## How To Use This Dictionary

- Choose a subject below, then scan the alphabetized terms in that section.
- Read an acronym and its expanded name together where an expansion is useful.
- Follow the project links at the end when you need exact interfaces or policy.
- If a dictionary entry conflicts with an owning spec, configuration, or source
  contract, follow the owning contract and correct this page in the same change.

## Subjects

- [Project and documentation](#project-and-documentation)
- [Git, GitHub, and DevOps](#git-github-and-devops)
- [Digital hardware and RTL](#digital-hardware-and-rtl)
- [RISC-V and CPU architecture](#risc-v-and-cpu-architecture)
- [Memory and MMIO](#memory-and-mmio)
- [Design verification and testbench](#design-verification-and-testbench)
- [Software and software images](#software-and-software-images)
- [FPGA and board flow](#fpga-and-board-flow)
- [UART and debug](#uart-and-debug)
- [PS2 and keyboard input](#ps2-and-keyboard-input)
- [VGA and display](#vga-and-display)
- [Tools, build, and CI](#tools-build-and-ci)
- [Wiki and generated website](#wiki-and-generated-website)

## Project And Documentation

| Subject | Term | Short explanation |
| --- | --- | --- |
| Project | Acceptance criteria | Observable conditions that must be true before work is complete. |
| Project | Acceptance lens | The high-level viewpoint used to judge whether the project meets its goals. |
| Project | Affected areas | Repository paths or systems expected to change for an issue. |
| Project | Artifact | A file or report produced or used by a workflow. |
| Project | BKM | Best Known Methodology; the project rules and preferred working patterns for a subject. |
| Project | Clean rebuild | Recreating FROG from checked-in issues, specs, and source without hidden design context. |
| Project | Closure comment | Final issue note describing the outcome, difficulty, resolution, and remaining handoff. |
| Project | Contract | A documented behavior, interface, format, or rule that implementations must follow. |
| Project | Dependency | Work or a condition that must be completed before another task can proceed. |
| Project | Discipline | A project area such as RTL, DV, software, FPGA, tools, DevOps, or wiki. |
| Project | `frog-bui` | The repository for the human-led FROG clean rebuild and workshop. |
| Project | F.R.O.G / FROG | The project name; this repository does not define a longer expansion. |
| Project | Generated output | Re-creatable build, test, report, or site files that are not source. |
| Project | Governed path | A path whose rules or behavior are owned by a named BKM or specification. |
| Project | Handoff | Information left for the reviewer, next issue, or future maintainer. |
| Project | HAS | High-Level Architecture Specification; the project-wide RTL architecture and timing contract. |
| Project | In scope | Work that the issue explicitly requires. |
| Project | Issue | A bounded unit of planned work tracked in GitHub. |
| Project | Living spec | A specification updated as the implementation and project understanding evolve. |
| Project | MAS | Module Architecture Specification; the contract for an RTL module or subsystem. |
| Project | Milestone | A named group of issues that delivers a larger project stage or version. |
| Project | Out-of-order issue | Approved standalone work outside the normal numbered issue sequence. |
| Project | Out of scope | Work intentionally excluded or deferred from the current issue. |
| Project | Placeholder | A reserved file, module, or behavior that a later issue is expected to fill. |
| Project | PRD | Product Requirements Document; explains users, goals, non-goals, and acceptance intent. |
| Project | Rebuildability | Ability to recreate the project using only its checked-in evidence. |
| Project | Roadmap | The ordered plan of issues and milestones leading to the final project. |
| Project | Root layout | The canonical directory structure and ownership of repository paths. |
| Project | Scaffold | An initial structure that later issues fill with concrete behavior. |
| Project | Source | Checked-in implementation or documentation that is maintained in version control. |
| Project | Source of truth | The one authoritative owner for a value, behavior, or policy. |
| Project | Spec | A version-controlled description of required behavior, structure, or interfaces. |
| Project | Spec-driven development | Updating specifications and implementation together as behavior changes. |
| Project | TLDR | “Too long; didn’t read”; a short summary at the start of a document. |
| Project | Traceability | Clear links between issues, specs, source, tests, commits, and review evidence. |
| Project | Validation ladder | The ordered check levels from docs through tools, RTL, DV, and FPGA. |
| Project | `workdir/` | Ignored directory for generated builds, logs, reports, and other local output. |
| Project | Workshop | The issue-by-issue process used to build and learn the FROG project. |

## Git GitHub And DevOps

| Subject | Term | Short explanation |
| --- | --- | --- |
| Git/DevOps | Approval | A reviewer’s recorded permission or positive review for an action or change. |
| Git/DevOps | Base branch | The branch a pull request proposes to change, normally `main`. |
| Git/DevOps | Branch | A named line of Git development with its own commits. |
| Git/DevOps | Check | An automated result attached to a commit or pull request. |
| Git/DevOps | Checkout | The files and branch currently available in a working directory. |
| Git/DevOps | CI | Continuous Integration; automated checks run when code is proposed or changed. |
| Git/DevOps | CI/CD | Continuous Integration and Continuous Delivery or Deployment. |
| Git/DevOps | Clone | A local copy of a Git repository and its history. |
| Git/DevOps | Commit | A saved Git snapshot with an author, message, and parent history. |
| Git/DevOps | Conflict | Competing changes Git cannot combine automatically. |
| Git/DevOps | Default branch | The repository’s main integration branch, here named `main`. |
| Git/DevOps | Diff | A line-by-line view of changes between two file states or commits. |
| Git/DevOps | Draft PR | A pull request that is published but not yet ready for final review. |
| Git/DevOps | Fetch | Download remote Git history without merging it into the current branch. |
| Git/DevOps | Gate | A required condition that blocks progress until it passes. |
| Git/DevOps | Git | The version-control system used to track repository history. |
| Git/DevOps | GitHub | The hosted service used for this repository, issues, PRs, and Actions. |
| Git/DevOps | GitHub Actions | GitHub’s system for running automated workflow jobs. |
| Git/DevOps | GitHub Pages | GitHub hosting used for the generated FROG documentation site. |
| Git/DevOps | Head branch | The branch containing the changes proposed by a pull request. |
| Git/DevOps | Hosted runner | A temporary machine supplied by GitHub for portable CI checks. |
| Git/DevOps | Issue body | The full scope, references, tests, and handoff text inside an issue. |
| Git/DevOps | Job | A group of CI steps executed on one runner. |
| Git/DevOps | Label | GitHub metadata showing state, discipline, runner need, or another category. |
| Git/DevOps | `main` | The repository’s default integration branch. |
| Git/DevOps | Merge | Combine one branch’s commits into another branch. |
| Git/DevOps | Origin | The conventional local name for the main remote Git repository. |
| Git/DevOps | PR | Pull Request; a proposal to review and merge branch changes. |
| Git/DevOps | Push | Upload local commits and branch references to a remote repository. |
| Git/DevOps | Remote | A named connection from a local repository to another Git repository. |
| Git/DevOps | Required check | An automated check that must pass before merging. |
| Git/DevOps | Review | Independent examination and feedback on proposed changes. |
| Git/DevOps | Runner | The machine that executes a CI job. |
| Git/DevOps | Self-hosted runner | A project-controlled machine used for licensed tools or hardware access. |
| Git/DevOps | Stage / staging | Select exact local changes to include in the next Git commit. |
| Git/DevOps | State label | A label such as `state:open`, `state:in-progress`, or `state:in-review`. |
| Git/DevOps | Status check | A reported success, failure, pending, or skipped result for a commit. |
| Git/DevOps | Workflow | A checked-in definition of automated jobs, triggers, and steps. |
| Git/DevOps | Worktree | A separate working directory attached to the same Git repository. |

## Digital Hardware And RTL

| Subject | Term | Short explanation |
| --- | --- | --- |
| RTL | Active high | A signal is asserted when its value is `1`. |
| RTL | Active low | A signal is asserted when its value is `0`. |
| RTL | `always_comb` | SystemVerilog block for combinational logic with automatic sensitivity. |
| RTL | `always_ff` | SystemVerilog block for clocked state such as flip-flops. |
| RTL | Assertion | An executable rule that reports when required hardware behavior is violated. |
| RTL | Asynchronous | Not aligned to the receiving circuit’s clock. |
| RTL | Bit | One binary value: `0` or `1`. |
| RTL | Bitfield | A group of bits inside a larger value with one defined meaning. |
| RTL | Blocking assignment | `=` assignment that updates immediately inside a procedural block. |
| RTL | Bubble | An invalid pipeline slot that performs no architectural work. |
| RTL | Bus | A group of related signals carrying data, addresses, or control. |
| RTL | Bypass | Directly use a new value before it is stored in its normal destination. |
| RTL | CDC | Clock Domain Crossing; moving information safely between different clocks. |
| RTL | Clock | Repeating timing signal that coordinates synchronous state updates. |
| RTL | Clock cycle | One complete period of the clock. |
| RTL | Combinational logic | Logic whose output depends only on current input values. |
| RTL | Control path | Logic deciding valid, stall, flush, redirect, and operation selection. |
| RTL | Datapath | Logic carrying and transforming instruction or data values. |
| RTL | DFF | D-type flip-flop; stores a value on a clock edge. |
| RTL | `DFF_EN` | Project macro for a flip-flop that updates only when enabled. |
| RTL | `DFF_MEM` | Project macro for enable-controlled array or register-memory state. |
| RTL | `DFF_MEM_RST` | Project macro for resettable, enable-controlled array state. |
| RTL | `DFF_RST` | Project macro for a flip-flop that resets to zero. |
| RTL | `DFF_RST_EN` | Project macro for a resettable, enable-controlled flip-flop. |
| RTL | `DFF_RST_VAL` | Project macro for a flip-flop with an explicit reset value. |
| RTL | Elaboration | Simulator or synthesis step that builds the module hierarchy and parameters. |
| RTL | Enable | A condition allowing state to update. |
| RTL | Enum | A type with a named set of allowed encoded values. |
| RTL | Flop / flip-flop | A one-bit or multi-bit storage element updated by a clock edge. |
| RTL | Flush | Remove younger speculative work after a redirect or exception. |
| RTL | Forwarding | Send a pipeline result directly to a consumer before register writeback. |
| RTL | FPGA I/O record | A typed bundle of switches, keys, LEDs, HEX, or display signals. |
| RTL | `FROG_ASSERT` | Project macro for a clocked assertion disabled during reset. |
| RTL | `FROG_ASSERT_KNOWN` | Project assertion checking that a signal is not unknown or `X`. |
| RTL | `FROG_ASSERT_NEVER` | Project assertion checking that an illegal condition never occurs. |
| RTL | `FROG_ASSERT_STABLE_WHEN` | Project assertion checking that a held signal stays unchanged. |
| RTL | FSM | Finite State Machine; state plus rules for moving between states. |
| RTL | Generate block | SystemVerilog construct that creates repeated or conditional hardware. |
| RTL | Handshake | Signals, often valid and ready, that agree when a transfer occurs. |
| RTL | HDL | Hardware Description Language, such as SystemVerilog. |
| RTL | Hold | Prevent selected state from advancing for one or more cycles. |
| RTL | Instance | One use of a module inside another module. |
| RTL | Interface | A defined boundary of signals or a SystemVerilog interface bundle. |
| RTL | IP | Intellectual Property block; a reusable hardware or subsystem design. |
| RTL | Kill | Mark a pipeline instruction so it cannot create architectural effects. |
| RTL | Lint | Static checks for suspicious code, style problems, and some design errors. |
| RTL | Logic | SystemVerilog variable type that can represent `0`, `1`, `X`, or `Z`. |
| RTL | Macro | Reusable source pattern expanded by the preprocessor. |
| RTL | Module | A named hardware block with ports and internal implementation. |
| RTL | Mux | Multiplexer; selects one of several values for one output. |
| RTL | Next state | The combinational value that will be stored on the next clock edge. |
| RTL | Nonblocking assignment | `<=` assignment used for clocked logic updates. |
| RTL | Package | SystemVerilog container for shared types, constants, and functions. |
| RTL | Packed struct | A named bundle of fields represented as one packed bit vector. |
| RTL | Parameter | A configurable value fixed when hardware is elaborated. |
| RTL | Port | A module’s named input, output, or bidirectional connection. |
| RTL | `_Q100H` | FROG suffix for the fetch-side or earliest pipeline stage. |
| RTL | `_Q101H` | FROG suffix for a decode-stage value. |
| RTL | `_Q102H` | FROG suffix for an execute or control-decision-stage value. |
| RTL | `_Q103H` | FROG suffix for a memory-access-stage value. |
| RTL | `_Q104H` | FROG suffix for a writeback or retirement-stage value. |
| RTL | Ready | Handshake signal saying the receiver can accept or advance data. |
| RTL | Redirect | Change control flow to a new program-counter value. |
| RTL | Register | Clocked hardware state; context distinguishes it from a CPU register. |
| RTL | Reset | Signal that puts state into a defined starting condition. |
| RTL | RTL | Register Transfer Level; clocked hardware described as state and data movement. |
| RTL | Sequential logic | Logic with state that changes on clock events. |
| RTL | Signal | A named hardware value or connection. |
| RTL | Simulation | Execute a hardware model in software to observe behavior. |
| RTL | SoC | System on Chip; CPU, memories, and peripherals integrated as one system. |
| RTL | Stall | Pause pipeline progress until a dependency or resource is ready. |
| RTL | Struct | A type grouping several named fields into one record. |
| RTL | SVA | SystemVerilog Assertions; the language used to express temporal hardware rules. |
| RTL | Synchronous | Coordinated by the same clock or a defined clock edge. |
| RTL | Synthesis | Convert RTL into a hardware netlist for an FPGA or ASIC. |
| RTL | SystemVerilog / SV | The hardware design and verification language used by FROG. |
| RTL | Valid | Handshake or pipeline signal saying a payload contains meaningful data. |
| RTL | Waveform | Time-based display of simulated signal values. |
| RTL | `X` / unknown | Simulation value meaning a bit is not known as `0` or `1`. |
| RTL | `Z` / high impedance | Simulation value meaning a signal is not actively driven. |

## RISC-V And CPU Architecture

| Subject | Term | Short explanation |
| --- | --- | --- |
| CPU | ADD / ADDI | Add two registers, or add a register and an immediate value. |
| CPU | Address | Number identifying a byte location or device register. |
| CPU | ALU | Arithmetic Logic Unit; performs arithmetic, shifts, and logical operations. |
| CPU | Architectural state | Programmer-visible state such as PC, registers, memory effects, and CSRs. |
| CPU | AUIPC | Add Upper Immediate to PC; builds a PC-relative value. |
| CPU | BEQ / BNE | Branch when two registers are equal or not equal. |
| CPU | BGE / BLT | Branch on signed greater-or-equal or less-than comparison. |
| CPU | Branch | Instruction that may change control flow based on a condition. |
| CPU | Branch target | Address selected when a branch or jump redirects execution. |
| CPU | Byte | Eight bits of data. |
| CPU | Commit | Point where an instruction’s architectural effects become official. |
| CPU | Control flow | The order of instruction addresses executed by the CPU. |
| CPU | CPU | Central Processing Unit; executes instructions and controls program flow. |
| CPU | CSR | Control and Status Register; special register for machine state and control. |
| CPU | `cycle` / `mcycle` | CSR counters representing processor clock cycles. |
| CPU | Decode | Interpret instruction bits and produce control information. |
| CPU | Destination register | Register written by an instruction, normally named `rd`. |
| CPU | Exception | Synchronous event caused by an instruction or access problem. |
| CPU | Execute | Pipeline stage that performs ALU, comparison, and target calculations. |
| CPU | FENCE | RISC-V instruction for ordering memory or I/O operations. |
| CPU | Fetch | Read the next instruction using the program counter. |
| CPU | `funct3` | Three instruction bits that refine an opcode’s operation. |
| CPU | `funct7` | Seven instruction bits that further distinguish some operations. |
| CPU | Halfword | Sixteen bits, or two bytes, of data. |
| CPU | Hazard | Pipeline dependency that could produce an incorrect result without handling. |
| CPU | Illegal instruction | Bit pattern not supported as a legal instruction by the current CPU. |
| CPU | Immediate | Constant value encoded directly inside an instruction. |
| CPU | `instret` / `minstret` | CSR counters for architecturally retired instructions. |
| CPU | Instruction | Encoded CPU operation, 32 bits in the FROG RV32I design. |
| CPU | ISA | Instruction Set Architecture; the programmer-visible instruction contract. |
| CPU | JAL | Jump And Link; redirects and saves a return address. |
| CPU | JALR | Jump And Link Register; jumps to an address based on a register. |
| CPU | Kill / squash | Prevent an in-flight instruction from committing. |
| CPU | LB / LBU | Load one byte with sign extension or zero extension. |
| CPU | LH / LHU | Load one halfword with sign extension or zero extension. |
| CPU | Load | Read data from memory or a memory-mapped device into a register. |
| CPU | Load-use hazard | A consumer needs a load result before that result is ready. |
| CPU | LSB | Least Significant Bit; the lowest-value bit of a number. |
| CPU | LUI | Load Upper Immediate; places an immediate value in the upper bits. |
| CPU | LW | Load Word; reads a 32-bit value. |
| CPU | `mcause` | Machine CSR describing why a trap occurred. |
| CPU | `mcountinhibit` | Machine CSR controlling whether selected counters increment. |
| CPU | `mepc` | Machine Exception Program Counter; stores a trap return address. |
| CPU | Microarchitecture | The internal pipeline and logic used to implement the ISA. |
| CPU | `misa` | Machine CSR describing supported instruction-set extensions. |
| CPU | Misaligned access | Memory access whose address does not satisfy its alignment requirement. |
| CPU | `mret` | Machine-return instruction that resumes after a trap. |
| CPU | MSB | Most Significant Bit; the highest-value bit of a number. |
| CPU | `mscratch` | Machine CSR available as software-controlled scratch storage. |
| CPU | `mtvec` | Machine CSR holding the trap-handler entry address. |
| CPU | NOP | No Operation; instruction that intentionally makes no useful state change. |
| CPU | Opcode | Main instruction field identifying the broad operation class. |
| CPU | Operand | Input value used by an instruction. |
| CPU | PC | Program Counter; address of the current or next instruction. |
| CPU | Pipeline | Overlap several instructions across fetch, decode, execute, memory, and writeback. |
| CPU | Pipeline stage | One timed step of instruction processing. |
| CPU | RAW hazard | Read-After-Write dependency on a value produced by an earlier instruction. |
| CPU | `rd` | RISC-V instruction field naming the destination register. |
| CPU | Reference model | Independent predictor of the CPU’s architectural behavior. |
| CPU | Register file | Array of the CPU’s general-purpose registers. |
| CPU | Retire / retirement | Commit a completed instruction and publish its architectural effects. |
| CPU | RISC-V | Open instruction-set architecture used by the FROG CPU. |
| CPU | `rs1` / `rs2` | RISC-V instruction fields naming the two source registers. |
| CPU | RV32I | 32-bit RISC-V base integer instruction set. |
| CPU | SB / SH / SW | Store byte, halfword, or word to memory. |
| CPU | Shift | Move bits left or right while filling the newly opened positions. |
| CPU | Signed | Number interpretation where the high bit represents the sign. |
| CPU | Sign extension | Widen a signed value by copying its sign bit. |
| CPU | SLL / SLLI | Logical left shift by a register or immediate amount. |
| CPU | Speculative | In-flight work that may later be flushed before commit. |
| CPU | SRA / SRAI | Arithmetic right shift that preserves the sign. |
| CPU | SRL / SRLI | Logical right shift that fills with zeros. |
| CPU | Store | Write register data to memory or a memory-mapped device. |
| CPU | SUB | Subtract one register value from another. |
| CPU | SYSTEM instruction | RISC-V class containing CSR, trap, and environment operations. |
| CPU | Trap | Transfer control to special handling for an exception or system event. |
| CPU | Unsigned | Number interpretation with no sign; every bit contributes to magnitude. |
| CPU | Word | Thirty-two bits, or four bytes, in this project. |
| CPU | Writeback / WB | Pipeline stage that writes results and produces the retire record. |
| CPU | `x0` | RISC-V register permanently equal to zero; writes are ignored. |
| CPU | XLEN | Width of integer CPU registers; 32 for RV32I. |
| CPU | Zero extension | Widen a value by filling new high bits with zero. |

## Memory And MMIO

| Subject | Term | Short explanation |
| --- | --- | --- |
| Memory | Address decode | Determine which memory or device owns a requested address. |
| Memory | Address map / memory map | Table assigning address ranges to memories and devices. |
| Memory | Alignment | Requirement that an address be a multiple of a transfer size. |
| Memory | Aperture | Larger address range containing a family of mapped devices or registers. |
| Memory | Base address | First address of a memory region or device window. |
| Memory | Byte address | Address that identifies an individual byte. |
| Memory | Byte enable | One bit per byte lane saying which bytes a write may change. |
| Memory | Byte lane | One byte position inside a wider data word. |
| Memory | Combinational read | Read whose output changes without waiting for a clocked response register. |
| Memory | Data width | Number of bits transferred in one normal data value. |
| Memory | DMEM | Data Memory; stores program data, stack, and load/store contents. |
| Memory | Effective address | Final address calculated by an instruction, usually `rs1 + immediate`. |
| Memory | Endianness | Rule for ordering bytes of a multi-byte number in memory. |
| Memory | IMEM | Instruction Memory; stores the program instructions fetched by the CPU. |
| Memory | Little-endian | Stores the least-significant byte at the lowest address. |
| Memory | Mask | Bit pattern selecting which fields or bits may be read or written. |
| Memory | Memory region | Named, bounded address range with one owner and behavior. |
| Memory | Memory request | Address, command, data, and controls sent to the memory subsystem. |
| Memory | Memory response | Read data, valid state, or error returned for a memory request. |
| Memory | MIF | Memory Initialization File; text format for initial FPGA memory contents. |
| Memory | MMIO | Memory-Mapped Input/Output; devices accessed using normal load/store addresses. |
| Memory | Offset | Distance from a region’s base address to a register or field. |
| Memory | Peripheral | Hardware device outside the CPU core, such as UART, VGA, or PS/2. |
| Memory | RAM | Random-Access Memory; writable storage addressed by location. |
| Memory | Read-only / RO | Value may be read but writes are ignored or rejected. |
| Memory | Read-write / RW | Value may be both read and changed by writes. |
| Memory | Region-local index | Address converted to a word or byte position inside one selected region. |
| Memory | Reserved bit | Bit with no current function that normally reads as zero. |
| Memory | Synchronous read | Read whose result is captured or returned on a clock edge. |
| Memory | VGA font memory | 4096-byte region storing 256 glyphs with 16 rows each. |
| Memory | VGA text memory | 4096-byte region whose first 2400 bytes hold the 80x30 text grid. |
| Memory | Volatile access | Software access that the compiler must perform exactly as requested. |
| Memory | Window | A smaller mapped address range inside a larger aperture. |
| Memory | Word address | Index selecting a whole 32-bit word rather than an individual byte. |
| Memory | Write mask | Mask limiting which register bits a write may change. |

## Design Verification And Testbench

| Subject | Term | Short explanation |
| --- | --- | --- |
| DV | Active agent | Testbench agent that includes a driver and generates stimulus. |
| DV | Agent | Groups a protocol’s driver, BFM, monitor, and configuration. |
| DV | Architectural comparison | Compare committed CPU effects instead of private pipeline timing. |
| DV | ASE | Altera Starter Edition of ModelSim; compiles but does not evaluate FROG assertions. |
| DV | BFM | Bus Functional Model; task-level control of cycle and protocol activity. |
| DV | Checker | Component that evaluates immediate, temporal, or end-of-test rules. |
| DV | Commit stream | Ordered sequence of instructions that actually retired. |
| DV | Component test | Focused test of one module, peripheral, or protocol block. |
| DV | Coverage | Measurement of which planned behavior was exercised. |
| DV | Directed test | Test using deliberately chosen inputs and expected outcomes. |
| DV | Driver | Converts test intent into legal interface activity through a BFM. |
| DV | DUT | Design Under Test; the hardware instance currently being verified. |
| DV | DV | Design Verification; proving the implementation matches its contracts. |
| DV | End-of-test policy | Rules deciding when a test passes, fails, or times out. |
| DV | Environment / `env` | Top-level testbench composition and pass/fail boundary. |
| DV | Expected vs actual | Predicted value compared with the value observed from the DUT. |
| DV | Fail-fast | Stop a regression at the first failing test. |
| DV | Integration test | Test that several subsystems work together. |
| DV | Level0 | Fast smoke and component regression used for normal iteration. |
| DV | Level1 | Broader directed and integration regression for review confidence. |
| DV | Level2 | Longer or wider regression for milestone-level confidence. |
| DV | Mailbox | SystemVerilog queue-like channel used to pass objects between components. |
| DV | Manifest | Checked-in data describing tests, selectors, timeouts, runners, and markers. |
| DV | ModelSim | HDL simulator used by the project’s executable test flows. |
| DV | Monitor | Passive component that observes DUT activity and publishes events. |
| DV | Negative test | Test that deliberately exercises illegal input or failure behavior. |
| DV | Observation | Structured sample produced by a monitor before commit qualification. |
| DV | Passive agent | Agent that observes but does not drive the DUT. |
| DV | Questa | Siemens HDL simulator with fuller SystemVerilog assertion support. |
| DV | Reference model | Independent implementation that predicts correct architectural results. |
| DV | Regression | Repeatable suite of tests run together for confidence. |
| DV | Required log marker | Text that must appear in output in addition to a zero exit code. |
| DV | Retirement tracker | Filters raw observations into completed, non-speculative commit events. |
| DV | Scoreboard | Compares expected and observed behavior and reports mismatches. |
| DV | Seed | Value used to reproduce pseudo-random test behavior. |
| DV | Sequence | Reusable ordered stimulus operations; separate from pass/fail intent. |
| DV | Simulator | Program that compiles and executes HDL models. |
| DV | Smoke test | Small, fast test proving a basic path works. |
| DV | Software-image test | Program image used as CPU and system stimulus. |
| DV | Stimulus | Inputs or operations applied to the DUT. |
| DV | TB / testbench | Verification code surrounding and checking the DUT. |
| DV | Test top | Top-level simulation module wiring the DUT and environment. |
| DV | Timeout | Maximum allowed wait before a test is declared failed. |
| DV | Transaction | Structured representation of one protocol operation or event. |
| DV | UVM | Universal Verification Methodology; FROG borrows its structure without the package. |
| DV | Virtual interface | Class-held reference to a SystemVerilog interface instance. |

## Software And Software Images

| Subject | Term | Short explanation |
| --- | --- | --- |
| Software | ABI | Application Binary Interface; binary rules for registers, calls, and data layout. |
| Software | API | Application Programming Interface; functions and types exposed to callers. |
| Software | Assembler | Tool that converts assembly source into machine-code objects. |
| Software | Assembly | Human-readable form of CPU instructions. |
| Software | Bare metal | Software running directly on hardware without an operating system. |
| Software | BIN | Raw binary bytes used as a memory-image artifact. |
| Software | Binutils | GNU tools such as linker, object copy, disassembler, and symbol utilities. |
| Software | `.bss` | Section for zero-initialized writable data. |
| Software | Callback | Function supplied by a caller so another component can request data or action. |
| Software | Compiler | Tool that translates a high-level language such as C into target code. |
| Software | Console | Character-oriented input or output interface built on platform services. |
| Software | CP437 | Code Page 437; 256-character font indexing used by the VGA font asset. |
| Software | Cross-compiler | Compiler running on the host but producing code for RISC-V. |
| Software | `crt0` | Startup assembly that establishes the first software execution environment. |
| Software | C smoke | Small freestanding C program that exercises platform APIs and writes a signature. |
| Software | `.data` | Section for initialized writable data placed in DMEM. |
| Software | Disassembly | Machine code converted back into readable instruction text. |
| Software | ELF | Executable and Linkable Format; main linked program and debug container. |
| Software | Entry point | Address or symbol where program execution begins, here `_start`. |
| Software | Freestanding | C environment that does not assume an operating system or hosted C library. |
| Software | GCC | GNU Compiler Collection; provides the bare-metal RISC-V C compiler. |
| Software | Hash | Fixed-size digest used to identify exact input or output content. |
| Software | Header | C file containing public declarations, constants, and types. |
| Software | Host | Computer running builders, compilers, tests, or UART tools. |
| Software | Host test | Native test redirecting hardware accesses into guarded host memory. |
| Software | Image manifest | JSON description of generated regions, paths, hashes, and build details. |
| Software | Intel HEX | Text format encoding binary data with addresses and checksums. |
| Software | Linker | Tool that combines object files and assigns final addresses. |
| Software | Linker map | Report showing final symbols and section placement. |
| Software | Linker script | File controlling memory regions, sections, stack, and link-time checks. |
| Software | Manifest selector | Stable name choosing one checked-in program and artifact plan. |
| Software | Memory image | File containing bytes or words to initialize a memory region. |
| Software | Nonblocking polling | Check for input and return immediately when none is available. |
| Software | Object file | Compiled but not yet fully linked machine code and metadata. |
| Software | Polling | Repeatedly checking a device or callback for available data. |
| Software | Program signature | Known memory value showing which software path completed. |
| Software | `.rodata` | Section containing read-only constants placed with code in IMEM. |
| Software | Runtime | Minimal support functions available while target software runs. |
| Software | Section | Named group of code or data placed by the linker. |
| Software | Selector | Stable name choosing a program or builder flow, such as `c-smoke`. |
| Software | Side effect | Observable change such as a register write, memory write, or display update. |
| Software | Stack | Memory used for function calls, saved registers, and local variables. |
| Software | Startup | First code after reset that prepares memory and calls `main`. |
| Software | Symbol | Named address for a function, variable, or linker-defined boundary. |
| Software | Symbol table | List of program symbols and their linked addresses. |
| Software | Target | RISC-V system on which the generated program is intended to run. |
| Software | `.text` | Section containing executable instructions. |
| Software | Toolchain | Related compiler, assembler, linker, and binary utilities. |

## FPGA And Board Flow

| Subject | Term | Short explanation |
| --- | --- | --- |
| FPGA | Bitstream | Configuration data that programs an FPGA’s hardware resources. |
| FPGA | Board I/O | Physical switches, keys, LEDs, displays, serial pins, and VGA pins. |
| FPGA | Constraint | Rule for pin placement, clocks, timing, or electrical behavior. |
| FPGA | DE10-Lite | Intel MAX 10 development board targeted by the FROG project. |
| FPGA | Fit / place and route | Assign synthesized logic to physical FPGA resources and connections. |
| FPGA | FPGA | Field-Programmable Gate Array; reconfigurable digital hardware device. |
| FPGA | Full compile | Complete Quartus flow through synthesis, fitting, timing, and output generation. |
| FPGA | Hardware validation | Test behavior on the physical FPGA board and connected devices. |
| FPGA | KEY | DE10-Lite push-button input group. |
| FPGA | LEDR | DE10-Lite red LED output group. |
| FPGA | MAX 10 | Intel FPGA device family used on the DE10-Lite board. |
| FPGA | MIF reload | Refresh FPGA memory initialization without rebuilding all logic when compatible. |
| FPGA | Pin assignment | Mapping a top-level signal to a physical FPGA package pin. |
| FPGA | PLL | Phase-Locked Loop; creates a required clock from a board reference clock. |
| FPGA | POF | Programmer Object File; nonvolatile FPGA programming artifact. |
| FPGA | Programming | Load a configuration artifact onto the FPGA or its configuration storage. |
| FPGA | QPF | Quartus Project File; identifies the Quartus project. |
| FPGA | QSF | Quartus Settings File; holds device, source, pin, and project assignments. |
| FPGA | Quartus | Intel FPGA software used for synthesis, fitting, timing, and programming. |
| FPGA | SDC | Synopsys Design Constraints file; describes clocks and timing requirements. |
| FPGA | SOF (FPGA) | SRAM Object File; volatile configuration file loaded into the FPGA. |
| FPGA | SW | DE10-Lite slide-switch input group; context distinguishes it from software. |
| FPGA | Synthesis report | Report describing synthesized logic, warnings, and resource use. |
| FPGA | Timing analysis | Check whether hardware paths meet their clock timing constraints. |
| FPGA | Timing closure | Process of making all required timing checks pass. |
| FPGA | Top-level wrapper | Module connecting project logic to the board’s physical ports. |
| FPGA | USB-Blaster | Hardware interface normally used to program the DE10-Lite FPGA. |
| FPGA | Vendor primitive | FPGA-specific hardware element supplied by the device vendor. |

## UART And Debug

| Subject | Term | Short explanation |
| --- | --- | --- |
| UART | 8-N-1 | Eight data bits, no parity bit, and one stop bit. |
| UART | Acknowledgement / ACK | Response confirming that one command or data beat was accepted. |
| UART | Baud | Serial symbols transmitted per second; often used as bit rate here. |
| UART | Beat | One 32-bit word operation inside a burst or image load. |
| UART | Burst read | One request that returns several consecutive words. |
| UART | Burst write | Several acknowledged writes to consecutive word addresses. |
| UART | COM port | Windows name for a serial device connection, such as `COM4`. |
| UART | CRC | Cyclic Redundancy Check; detects changed or malformed packet bits. |
| UART | CRC-16/CCITT | The 16-bit packet checksum used by the FROG UART protocol. |
| UART | Debug bridge | Hardware translating UART commands into CPU halt, reset, or memory requests. |
| UART | Frame error | Serial byte whose start or stop-bit timing is invalid. |
| UART | Halt | Stop the CPU safely before debug memory or reset operations. |
| UART | `load-image` | UART command sequence that writes generated memory words to a halted target. |
| UART | LSB first | Transmit the least-significant data bit before higher bits. |
| UART | Opcode | Packet field selecting read, write, halt, ping, or another command. |
| UART | Packet | Fixed group of bytes carrying one protocol request or response. |
| UART | Ping | Side-effect-free command used to check protocol communication. |
| UART | Protocol version | Packet field identifying the expected wire-format revision. |
| UART | `pyserial` | Python library used only for live serial-port access. |
| UART | Reset-PC | Debug command that returns the CPU program counter to its reset address. |
| UART | Resume | Release a halted CPU so instruction execution continues. |
| UART | Retry | Sending an operation again after failure; the UART CLI does not do this automatically. |
| UART | RX | Receive path carrying data from the serial line into the system. |
| UART | Sequence number | Packet identifier that a response must echo. |
| UART | Serial | Sending bits one after another over a small number of wires. |
| UART | SOF (UART) | Start Of Frame; byte marking the beginning of a packet. |
| UART | Start bit | Low bit indicating the beginning of a UART byte. |
| UART | Status | Response code reporting OK or a specific error. |
| UART | Stop bit | High bit marking the end of a UART byte. |
| UART | TX | Transmit path carrying data from the system onto the serial line. |
| UART | UART | Universal Asynchronous Receiver/Transmitter; common serial interface. |

## PS2 And Keyboard Input

| Subject | Term | Short explanation |
| --- | --- | --- |
| PS/2 | Break code | Scan-code event indicating that a key was released. |
| PS/2 | Caps Lock | Modifier state that changes letter case until toggled again. |
| PS/2 | `E0` prefix | Set-2 byte indicating an extended key code follows. |
| PS/2 | `F0` prefix | Set-2 byte indicating the following scan code is a key release. |
| PS/2 | FIFO | First-In, First-Out queue that preserves keyboard event order. |
| PS/2 | Frame | Complete serial group containing start, data, parity, and stop bits. |
| PS/2 | Keyboard translation | Convert scan codes and modifier state into typed key or ASCII events. |
| PS/2 | Make code | Scan-code event indicating that a key was pressed. |
| PS/2 | Modifier | Key such as Shift, Control, Alt, or Caps Lock that changes interpretation. |
| PS/2 | Overflow | New input arrived when the event FIFO had no free space. |
| PS/2 | Parity | Extra bit used to detect some transmission errors. |
| PS/2 | Pop | Remove and return the oldest FIFO entry. |
| PS/2 | Prefix | Byte that changes how the next scan code is interpreted. |
| PS/2 | PS/2 | Clocked serial protocol used by older keyboards and mice. |
| PS/2 | Scan code | Keyboard protocol value identifying a key event. |
| PS/2 | Set 2 | PS/2 scan-code set translated by the FROG keyboard library. |
| PS/2 | Sticky error | Error flag that remains set until software explicitly clears it. |
| PS/2 | Typematic | Automatic repeated make codes while a key remains held. |

## VGA And Display

| Subject | Term | Short explanation |
| --- | --- | --- |
| VGA | 640x480 | Visible VGA resolution: 640 horizontal by 480 vertical pixels. |
| VGA | Active video / visible | Raster interval in which RGB pixel output is displayed. |
| VGA | Back porch | Blank interval after sync and before the next visible area. |
| VGA | Blanking | Non-visible raster time when RGB output is forced off. |
| VGA | Character code | Byte in text memory selecting one font glyph. |
| VGA | Color index | Compact value selecting a display color. |
| VGA | Dual-clock RAM | Memory accessed from two ports using different clocks. |
| VGA | Font | Collection of bitmap glyphs used to draw character codes. |
| VGA | Foreground / background | Colors used for set and clear glyph pixels. |
| VGA | Frame | One complete top-to-bottom raster scan. |
| VGA | Front porch | Blank interval after visible pixels and before sync. |
| VGA | Glyph | Bitmap image representing one character. |
| VGA | HBLANK | Status indicating the horizontal raster is outside visible pixels. |
| VGA | HS / HSYNC | Horizontal synchronization signal marking line timing. |
| VGA | IRGB | Intensity, Red, Green, Blue; four-bit color index used by FROG. |
| VGA | Pixel | One colored point in the displayed image. |
| VGA | Pixel clock | Clock advancing one raster pixel position at a time. |
| VGA | Raster | Regular left-to-right, top-to-bottom scan of display positions. |
| VGA | RGB | Red, Green, Blue color-channel signals. |
| VGA | Scanout | Reading display memory and producing timed pixel signals. |
| VGA | Sync polarity | Whether a sync pulse is active high or active low. |
| VGA | Text cell | One row-and-column position storing a character code. |
| VGA | Text mode | Display method that renders character codes through a font. |
| VGA | VBLANK | Status indicating the vertical raster is outside visible lines. |
| VGA | VGA | Video Graphics Array; display timing and analog RGB interface family. |
| VGA | VS / VSYNC | Vertical synchronization signal marking frame timing. |

## Tools Build And CI

| Subject | Term | Short explanation |
| --- | --- | --- |
| Tools/CI | Action | One builder operation selected by a command-line flag. |
| Tools/CI | Argument | Value or option supplied to a command-line program. |
| Tools/CI | Bootstrap | Minimal hosted-safe checks that prove basic repository setup and configuration. |
| Tools/CI | Builder | Project-owned tool coordinating builds, tests, images, FPGA flows, and reports. |
| Tools/CI | Build graph | Declared relationships between build actions, inputs, and outputs. |
| Tools/CI | CLI | Command-Line Interface; text-based control suitable for humans and automation. |
| Tools/CI | Config QA | Quality checks for checked-in configuration files and required markers. |
| Tools/CI | Dependency | External tool, library, file, or target required by a flow. |
| Tools/CI | Diagnostic | Information explaining a result, warning, error, or recovery step. |
| Tools/CI | Dry-run | Validate and show a plan without performing its expensive or external effects. |
| Tools/CI | Entrypoint | Supported command or wrapper used to start a tool. |
| Tools/CI | Exit code | Integer returned by a program: `0` success, nonzero failure or usage error. |
| Tools/CI | Flag | Named command-line option such as `-json` or `--dry-run`. |
| Tools/CI | `FORCE_COLOR` | Environment setting that forces colored builder text output. |
| Tools/CI | `frog-build` | Repository wrapper around the Python builder. |
| Tools/CI | `frog-build-sim` | Planned friendly frontend mapping common requests to builder actions. |
| Tools/CI | `frog-uart-ctrl` | Host CLI for the fixed FROG UART/debug protocol. |
| Tools/CI | GUI | Graphical User Interface; interactive controls and visual status. |
| Tools/CI | Help | Tool output describing supported commands, arguments, and flags. |
| Tools/CI | Host check | Report showing whether required and future external tools are available. |
| Tools/CI | JSON | JavaScript Object Notation; machine-readable structured data format. |
| Tools/CI | Latest log | Stable path pointing to the newest full transcript for an action. |
| Tools/CI | Log | Detailed time-ordered output from a build, test, or tool. |
| Tools/CI | Marker | Required output text used to confirm a tool or test reached a result. |
| Tools/CI | `NO_COLOR` | Standard environment setting that disables colored terminal output. |
| Tools/CI | PATH | Host search list used to locate executable tools. |
| Tools/CI | Planned result | Dry-run selection that has not executed the actual test. |
| Tools/CI | Python builder | `tools/build/frog_builder.py`, the main project automation implementation. |
| Tools/CI | Report | Structured summary of commands, results, counts, paths, and diagnostics. |
| Tools/CI | Schema | Versioned definition of required fields and meanings in structured data. |
| Tools/CI | Selector | Stable name choosing a test, program, image, level, or target. |
| Tools/CI | Standard library | Modules included with Python and requiring no extra package install. |
| Tools/CI | `stderr` | Standard stream normally used for errors and diagnostics. |
| Tools/CI | `stdout` | Standard stream normally used for program results and text output. |
| Tools/CI | Target | Named build or validation operation and its declared behavior. |
| Tools/CI | Transcript | Complete captured command and tool output retained in a log. |
| Tools/CI | TTY | Interactive terminal; used to decide whether color output is appropriate. |
| Tools/CI | Unit test | Small automated test of one function, class, or contract. |
| Tools/CI | UX | User Experience; how understandable and predictable a tool feels. |
| Tools/CI | Wrapper | Small script providing a stable way to invoke another tool. |
| Tools/CI | YAML | Human-readable configuration format used by project seed files. |

## Wiki And Generated Website

| Subject | Term | Short explanation |
| --- | --- | --- |
| Wiki | Accessibility | Design that keeps content usable with keyboards, assistive tools, and varied displays. |
| Wiki | Anchor | Named location inside a page, usually generated from a heading. |
| Wiki | Asset | Image, stylesheet, script, or other file used by generated pages. |
| Wiki | Breadcrumb | Navigation trail showing the current page’s place in the hierarchy. |
| Wiki | Canonical route | One official generated URL for a source page. |
| Wiki | Compatibility redirect | Small generated page forwarding an old URL to its current route. |
| Wiki | CSS | Cascading Style Sheets; controls the generated site’s visual presentation. |
| Wiki | Fenced code block | Markdown block surrounded by backticks for code or Mermaid text. |
| Wiki | HTML | HyperText Markup Language; structure of generated web pages. |
| Wiki | Internal link | Link from one published project page to another. |
| Wiki | JavaScript / JS | Browser code used for theme and mobile navigation behavior. |
| Wiki | Link validation | Check that referenced files, pages, anchors, and images exist. |
| Wiki | Markdown | Plain-text authoring format used as the permanent wiki source. |
| Wiki | Mermaid | Text language rendered into diagrams in the generated site. |
| Wiki | Navbar | Top navigation bar for the site’s main sections. |
| Wiki | Renderer | Software converting Markdown source into HTML. |
| Wiki | Responsive | Layout that adapts to desktop, tablet, mobile, and print sizes. |
| Wiki | Route | Generated output filename or URL assigned to a source page. |
| Wiki | Sidebar | Hierarchical navigation list for pages inside a section. |
| Wiki | Slug | URL-safe text derived from a title or path. |
| Wiki | Static site | Pre-generated HTML, CSS, and JS served without a database backend. |
| Wiki | Template | Reusable HTML shell surrounding generated page content. |
| Wiki | Theme | Coordinated site colors and styles, such as light or dark mode. |
| Wiki | TOC | Table of Contents; links to headings inside a page. |
| Wiki | URL | Uniform Resource Locator; address used to open a web page or asset. |
| Wiki | Wiki generator | Builder-owned tool that validates Markdown and creates the static site. |

## Authoritative Detail

Use these starting points when a short dictionary entry is not enough:

- [System Architecture](system-architecture.md) for the complete system shape
  and memory-map ownership.
- [RTL BKM](../src/rtl/BKM-RTL.md) and
  [RTL HAS](../src/rtl/HAS.md) for hardware style, timing, and architecture.
- [DV BKM](../src/dv/BKM-dv.md) for test strategy and regression terminology.
- [Software BKM](../src/sw/BKM-sw.md) for startup, runtime, APIs, and images.
- [FPGA BKM](../src/fpga/BKM-fpga.md) for board and generated-artifact flows.
- [Tool BKM](../tools/BKM-tools.md) for CLI, JSON, dry-run, and error behavior.
- [GitHub BKM](../devops/BKM-gh.md) for issues, branches, PRs, CI, and review.
