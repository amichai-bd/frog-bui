# 1 Motivation, objectives and requirements

## 1.1 From a processor exercise to a usable computer

A processor can correctly add two numbers and still be far from a usable computer. A person needs a way to supply a program, enter information, see results and recover when something goes wrong. The engineering problem addressed by FROG is to connect these responsibilities into one explainable system on a field-programmable gate array (FPGA). An FPGA is configured to implement digital circuits; the circuit then executes software. Configuring the circuit and loading a program into its memory are distinct operations.

FROG combines a project-owned RISC-V processor, instruction and data memories, device registers, serial communication, keyboard input and a text display. Bare-metal C software supplies startup, input decoding, console services and applications. Host tools build software, exchange validated packets and inspect the running machine. Verification and version-controlled specifications connect these layers. A complete computer in this report means this working hardware/software environment, not a general-purpose operating system or compatibility with every RISC-V extension. [1]-[3]

Consider a new illustrative interaction: Adi enters a name and the computer displays “Hello Adi!”. The target processor must execute a compiled program; keyboard events must become characters; a bounded input operation must place text in an application buffer; formatting must create the response; and a display controller must repeatedly turn character codes into pixels. This small task is a useful integration problem because almost every important boundary participates. The historical recording uses Ada, and that original spelling is preserved wherever recorded evidence appears. [14], [24]

:::figure setup

Figure 1 places this engineering story in its physical setting. The keyboard, board, breadboard and cables are genuine project equipment. The image is useful context, but component values and electrical acceptance require separate records. Its unknown capture date and loaded firmware are not inferred from the image.

## 1.2 Objectives and practical constraints

The first objective was architectural transparency: each stage should have a clear owner, and a reader should be able to follow an instruction, a load or a key event across the system. The second was useful interaction. A greeting, games and an editable BASIC environment exercise more than isolated arithmetic. The third was repeatable engineering: the same builder, memory map and test descriptors should support people, continuous integration and coding agents. These objectives favor small explicit interfaces over a large framework whose behavior is difficult to inspect. [3], [19], [21], [23]

The selected DE10-Lite board constrains the physical realization. FROG uses a MAX 10 10M50DAF484C7G device, on-chip memory blocks, a 50 MHz reference and a 25 MHz CPU/display clock. Instructions and writable data each occupy a 64 KiB logical region. Text and font each have a 4 KiB window. A constrained bare-metal runtime is therefore appropriate: fixed buffers, polling and bounded cooperative work are easier to reason about than dynamic allocation and an operating system. These choices are implementation decisions, not inherent requirements of the RISC-V instruction set. [2], [17], [27]

Other constraints are procedural. Licensed simulation and FPGA tools depend on a suitable local environment. Physical acceptance requires the actual board and human interaction with devices such as the joystick. Hosted checks can validate source, software and plans, but cannot establish those physical observations. Finite input queues require software to consume events promptly. The existing PS/2 connection further depends on a keyboard compatible with its documented 3.3 V supply. The design must make these limits visible instead of hiding them behind an overall “pass”.

:::table requirements | Requirement-to-evidence summary; status refers to the retained evidence, not a new test campaign.
Requirement | Implementation and evidence | Status / limit
Run useful target software | CPU, startup, image builder; greeting and game records | Implemented; historical simulation and board evidence [14], [15]
Consistent addresses | Canonical YAML and generated RTL/C/linker consumers | Implemented; source drift checks exist [2]
Interactive input and display | UART/PS2 queues, decoder, console and VGA | Implemented; later greeting VGA-oracle failures remain [10]
Editable programs | BASIC interpreter, editor and four RAM files | Implemented; recorded session; volatile storage [16], [24]
Physical keyboard | Receive-only interface and diagnostic bit | User-reported acceptance; no raw status transcript [20]
Complete timing sign-off | SDC and historical TimeQuest reports | Internal checks reported; external I/O not fully constrained [18]
Exhaustive CPU correctness | Directed independent-model comparison | Not established; no formal or exhaustive coverage claim [4], [19]

## 1.3 Contributions and scope

The central project contribution is integration with explicit contracts. CPU retirement gives verification a stable observation boundary. The canonical address map keeps C and RTL definitions aligned. A packet-based host interface serves both automation and a graphical user interface (GUI). Text/font separation lets software update a character without drawing every pixel. The BASIC interpreter demonstrates that editable language-level programs can run on the same processor without another hardware instruction set. Each contribution is explained through its mechanism and its available evidence in the following chapters.

The engineering method is also part of the project. Humans defined objectives and acceptance boundaries; AI coding agents assisted with source investigation, implementation, documentation and validation commands. Issues, isolated worktrees and pull requests made those changes reviewable. This report treats that process as engineering work with limitations, not as evidence that an agent independently proved its own output. Contribution attribution, including reused vendor tools and the limits of individual authorship records, is discussed in Chapter 9.

The report describes a pinned implementation and selected historical experiments. It does not claim a new hardware build, a new board run, a measured power figure or general performance superiority. The source edition is fixed at commit 4261cd4, including the approved final overview. Later open presentation and CI-policy work is outside this edition. This stable boundary allows the architecture, implementation and retained results to be compared without silently mixing versions. [1]
