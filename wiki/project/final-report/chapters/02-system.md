# 2 Complete-system architecture and memory

## 2.1 Responsibilities on the host and on the FPGA

Figure 2 separates the laptop from the computer implemented on the FPGA. The host runs the compiler, builder, command-line interface (CLI) and GUI. It can send control requests and software images over UART, a serial link with separate transmit and receive signals. The application itself runs on the FROG CPU. Its instructions come from instruction memory (IMEM), while variables, stacks and interpreter state use data memory (DMEM). Display hardware and input receivers continue operating alongside instruction execution. [3], [6], [7]

This distinction matters when interpreting a demonstration. Clicking a GUI button may ask the host to compile and load a program, but it does not move the game's rules onto the laptop. Conversely, a host C test can exercise the BASIC parser without exercising the FROG pipeline. An instruction-level simulation can check CPU behavior without establishing a physical monitor's acceptance of VGA timing. Location of execution is part of the claim, not a minor implementation detail.

The board top is an integration shell. It connects typed CPU, memory, UART, input and VGA records to physical pins. It does not implement a second copy of instruction decoding or console formatting. Within the platform, `rv_memory_subsystem` connects fetch, load/store and host paths. `rv_ls` shapes an address into a region request; `rv_mmio` owns individual peripheral-register behavior. VGA storage and scanout are separate child responsibilities. This division makes a failure easier to localize: incorrect address routing, an empty FIFO and incorrect character translation are different faults with different owners. [6], [17]

:::figure system

## 2.2 One shared address contract

The CPU uses 32-bit byte addresses and 32-bit data. The canonical map in `cfg/memory_map.yaml` generates shared constants in the RTL package and C header, plus the linker MEMORY block. The source is little-endian: the least significant byte of a word occupies its lowest byte address. Shared generation prevents a software header from silently addressing an old peripheral location after an RTL change. The map defines geometry and fields; behavioral code still determines what an accepted access does. [2]

:::table address_map | Source-derived address regions at snapshot S; endpoints are inclusive.
Region | Address range | Size | CPU / host use
IMEM | 0x00000000-0x0000FFFF | 64 KiB | CPU fetch and data reads; host image reads/writes
DMEM | 0x10000000-0x1000FFFF | 64 KiB | CPU and host data reads/writes
I/O envelope | 0x20000000-0x2000FFFF | 64 KiB | Address grouping, not one RAM
Peripheral registers | Base 0x20000000 | Defined offsets through 0x60 | Device state and side effects
VGA Text | 0x20001000-0x20001FFF | 4 KiB | CPU/host writable; scanout reads
VGA Font | 0x20002000-0x20002FFF | 4 KiB | CPU/host writable; glyph lookup reads

The YAML declares Text and Font as children of the broad MMIO envelope. This is a configuration hierarchy. The implementation routes them to distinct RAM targets before the peripheral-register decoder. It would be misleading to describe all addresses beginning with 0x2000 as registers inside `rv_mmio`. Similarly, IMEM's `rx` access policy describes the CPU's normal contract, not a permanent inability to initialize it: the host/image path can write instructions. CPU stores to IMEM are rejected; CPU data reads allow code-associated constants to reside there. [2], [6]

An address map is not memory protection. The design does not contain a memory management unit (MMU) or isolated processes. Software libraries improve bounds and naming, but they cannot create hardware isolation. An arbitrary incorrect pointer can still address a region permitted by the implemented access path. This is acceptable for a small controlled educational computer, provided it is not described as a protected multiuser platform.

## 2.3 From a load or store to an owner

For a load/store instruction, Execute forms `rs1 + immediate`. The memory stage carries the command, byte address, write data and access width. `rv_ls` decodes the region, creates a local word index and shifts byte enables to the addressed lanes. A byte load then extracts its selected lane; a signed load extends its sign bit, while an unsigned load inserts zeros. Naturally misaligned halfword and word operations are trapped before a harmful access is allowed. [3], [4], [6]

Figure 3 follows two accesses. A DMEM load sends an address and read request toward RAM; returned data travels back through extraction and writeback. A store to 0x20000038 instead updates the low ten bits of the LED register. The ordinary STORE instruction does not know what an LED is. Address decoding gives the operation its device-specific effect.

MMIO means memory-mapped input/output: device state is accessed through addresses using normal load/store operations. It is not ordinary RAM. A read of `PS2_DATA` can remove the oldest FIFO entry; reading switches samples live input; writing a write-one pulse field can clear a queue. Repeating such reads for debugging can change the state being investigated. In contrast, reading a DMEM word has no FIFO-pop meaning. The report's directional arrows distinguish requests and returned values for this reason.

The CPU data request belongs to Q103H and its registered response to Q104H. Response state is held when the relevant ready condition is low. Accepted-access qualification matters especially for side effects: a held request must not pop a queue repeatedly. Low-byte lane qualification also prevents an unrelated upper-byte operation from accidentally consuming an input event. The latency contract is part of correctness because writeback and the retirement record must refer to the same memory operation. [6]

:::figure access

## 2.4 Live host access and coherent loading

The host bridge uses a separate typed request/response path. It can inspect many locations while the CPU runs. DMEM's two ports serve different-word CPU and host requests concurrently; same-word requests are serialized before reaching RAM. IMEM's data-side port and VGA's CPU-side ports are shared, so a colliding host beat waits while CPU traffic proceeds. Display scanout has its own access path. These arrangements provide useful observability without claiming that every multiword observation is atomic. [6]

A screen read comprises successive memory transactions. If the application changes Text Memory during that interval, the resulting host snapshot can combine different moments. The same issue applies to separate X and Y joystick reads. The platform does not promise an atomic multi-register snapshot. Even a host read that is harmless for DMEM may consume an input FIFO entry. A tool must understand the selected address, not merely assume that “read” means non-invasive observation.

Replacing executable software has a stricter requirement than peeking at a variable. The acknowledged loader validates an image manifest, halts execution, writes the declared memories, resets the program counter and resumes. An explicit halt/reset sequence avoids executing a mixture of old and new instructions. This sequence loads software into the existing machine; it does not synthesize or configure a new CPU. The loader's checks and the image hashes bind the operation to specific inputs, while the board configuration remains a separately identified artifact. [7], [12], [21]

## 2.5 Interface decisions and alternatives

Separate instruction and data storage simplify simultaneous fetch and data access, while host access adds practical debug visibility. A single shared bus could reduce some wiring, but would require a different arbitration and stall contract. Text-mode display economizes software work and storage compared with a full color framebuffer, at the cost of cell geometry and global rather than per-cell color. Polling avoids an interrupt subsystem, at the cost of software service latency and finite-queue pressure. These are report interpretations of the implemented tradeoffs, not claims that every alternative was prototyped.

The architectural advantage is that the same interfaces recur across uses. A greeting, a game and the BASIC editor all read unified keyboard events and write the same display memory. Their application rules differ without changing the electrical receiver or pixel scanner. A source change can therefore be reviewed at its owning layer, with integration tests checking that the agreement across layers still holds. The next chapter examines the CPU timing contract that makes those software requests meaningful.
