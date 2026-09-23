# 6 Software platform and applications

## 6.1 Translation on the host, execution on FROG

A C source file is not directly executable by the processor. The host toolchain preprocesses includes and macros, compiles C into target operations, assembles machine instructions into object files and links the objects into a program. An object file can contain code, data, symbols and unresolved relocations. Linking combines the startup, runtime, application and selected assets, resolves references and assigns final addresses. GNU GCC and Binutils are standard external tools used by the project; FROG's contribution is their controlled integration and the target platform around them. [12], [29], [30]

Figure 14 separates the host artifact chain from target startup. The builder emits an Executable and Linkable Format (ELF) file containing sections and symbols, plus memory images, disassembly, symbols and a manifest. ELF is richer than a flat byte array. The manifest describes the images and their intended regions, allowing downstream tools to validate what will be loaded. Intermediate assembly need not be retained on disk for the conceptual assembly stage to occur.

:::figure toolchain

`frog.ld` places `.text`, `.rodata` and small read-only data in IMEM. Initialized writable data and the completion signature go in DMEM. The `.bss` section reserves zero-initialized static storage without a corresponding initialized payload. Display sections place text and font assets in their own regions. The linker reserves 4,096 bytes at the top of DMEM for the stack and asserts that data/BSS do not overlap that reservation. This is a static allowance, not a measurement of maximum stack depth. [12]

The image builder owns checks against the canonical map and records image identity. The host UART loader consumes the generated image manifest rather than guessing where a binary belongs. Software-image construction, software loading and FPGA configuration are separately observable stages. A compiler can succeed while a program later fails on an input edge case; a correctly built image can also be loaded onto an incompatible or incorrectly identified hardware configuration. Tool contracts reduce these risks but do not abolish them.

## 6.2 What happens before main

Reset begins at the processor's reset PC, where the linked `_start` code resides. A C function assumes a usable stack and correct initial static state; hardware reset alone does not establish those language-level conditions. `crt0.S` sets `sp` from `__stack_top`, walks from `__bss_start` to `__bss_end` storing zero words, installs the trap entry address in `mtvec` and calls `main`. The symbols come from the linker, so startup need not duplicate the memory map. [12]

:::code src/sw/crt0.S|7|22|Startup establishes the stack, clears BSS and installs trap entry before main; exact excerpt at S.

BSS is not the stack. BSS contains static-duration objects that start at zero, while the stack provides temporary call frames and automatic storage as execution proceeds. Initialized `.data` arrives through the DMEM image in this design; startup does not copy it from a ROM. The distinction explains why a software loader must initialize more than instruction bytes. A program that appears to start successfully can still malfunction if its data image, zeroed region or font image is wrong.

If `main` returns, the default startup path enters a terminal loop. A weak default trap entry keeps simple images linkable and loops safely; trap-aware images supply the strong `trap_entry.S`. That entry allocates a 64-byte frame, saves caller-visible registers, reads `mcause`, `mepc` and `mtval` into arguments, calls the C handler, restores registers and executes MRET. The ABI relies on the C callee preserving its own callee-saved registers. It does not establish nested-trap protection or an operating-system context switch. [12]

The default C trap policy can advance `mepc` by four, while an application-specific handler can inspect and change recovery behavior. Skipping a faulting instruction is a policy, not proof that the failed operation is harmless. The precise hardware record lets software make that decision without allowing the failed load/store to half-complete. Runtime helpers such as `memcpy` and `memset` supply operations the compiler may need in a freestanding environment.

## 6.3 Libraries make device contracts usable

Applications should name intent rather than repeat raw addresses. `<frog/mmio.h>` provides volatile accesses, masks and named helpers for LEDs, switches, keys and joystick samples. A volatile access tells the compiler that the operation must occur according to C's volatile rules; it does not create cache coherence, mutual exclusion or a hardware protection boundary. Correctness still depends on the address, width and device semantics. [13]

Display services expose bounded character cells, strings and font rows. The console keeps row, column, region and cursor behavior in an explicit structure. Keyboard services maintain decoder and source-selection state. This explicit state is useful for both target applications and deterministic host tests: alternate callbacks can supply input or collect output without inventing a live board. Such host tests check the software algorithm and API contract, while CPU execution remains a separate test.

Polling is a conscious design choice. The program checks status and consumes a queued event when one is present. Blocking helpers loop until input arrives or an error occurs; they do not rely on an interrupt or host operating system. Cooperative applications must return regularly to the input task so finite queues do not fill. This tradeoff keeps control flow visible, but a slow callback or unbounded computation can affect responsiveness.

## 6.4 Output: frog_printf to a visible character

`frog_printf` handles variable arguments and calls `frog_vprintf`; the latter ensures the default I/O state is initialized and delegates to `frog_output_vprintf`. The formatter turns values and format directives into a sequence of characters. Its output callback decides where each character goes. The default callback is the FROG console, not a UART stdout stream to the laptop. Figure 15 shows the chain and the software/hardware boundary. [13]

:::figure printf

For `frog_printf("Hello %s!\n", name_bytes)`, formatting emits the fixed text, characters from the string, punctuation and a newline. The console updates its cursor and applies control-character behavior. Printable characters go through `frog_vga_text_write` into the appropriate Text Memory cells. Only then does the independent VGA hardware read character codes, look up glyph rows and select colored pixels. Formatting, cursor management, memory storage and raster timing are separate mechanisms.

The callback is valuable because it isolates formatting from presentation. A test can collect emitted characters in a buffer; another output adapter could consume the same stream. The console is similarly more than a raw memory write: a newline changes position, and display boundaries require a defined policy. The formatter does not need to know the board's pin assignments, and the VGA renderer does not parse `%s` or know what a C string is.

The default facade lazily initializes its state. That initialization configures the display console and the unified input services, enables PS/2 receiving and clears keyboard input state. This behavior matters to integration tests: injecting a name before initialization has finished can result in the test's input being cleared. The greeting test therefore waits for observable post-initialization polling before sending events. An initialization race can look like a receiver failure unless the layers are traced carefully. [14], [19]

## 6.5 Input: polling, line collection and scanf parsing

`frog_scanf` is an input operation. It invokes `frog_vscanf`, which delegates to `frog_input_vscanf`. That function validates the format, calls `frog_readline` and only then parses the collected text. The line reader repeatedly invokes the configured character callback. In the default facade, `frog_stdio_getc` polls the unified keyboard decoder, accepts pressed events with nonzero character values and echoes them through the console. Input reception can occur while scanf is waiting; the software call does not assume all input finished independently beforehand. [13]

:::figure scanf

Figure 16 keeps decoding and parsing separate while preserving their actual call order. Hardware receives serial data and stores completed events. Software interprets Set-2 state to produce characters. The line reader collects those characters until carriage return or line feed, handling backspace/delete and reserving a terminator. The scanner finally interprets that text according to conversions such as signed decimal, unsigned decimal, hexadecimal, character or bounded string. An ASCII digit is still text until numeric parsing converts it to a value.

The default line buffer has capacity 128. The line reader retains space for the trailing NUL byte, counts excess characters and can return a truncation error after consuming the line. Backspace can reduce excess count or retained content. It rejects an embedded NUL as input error. These details make a bounded input service more predictable than blindly storing every received byte into the application's destination.

For `%s`, FROG requires an explicit positive field width and a `frog_scan_string_t` destination containing both a data pointer and capacity. With `%15s` and a 16-byte array, at most fifteen non-whitespace characters are copied and a NUL terminator follows. The scanner rejects a width greater than or equal to the destination capacity rather than assuming the caller allocated enough space. The width counts payload characters; the terminator needs an additional byte.

:::code src/sw/runtime/hello_name_minimal.c|9|23|The real greeting program checks the assignment count and writes a completion signature. Names in recordings remain unchanged [14].

The return value is the number of successful assignments, not a boolean meaning “the keyboard worked”. One string conversion must return one before the greeting success branch runs. Input or unsupported-format failures can return negative error codes; a parse mismatch can return the assignments completed so far. Applications must therefore check the expected result. FROG's facade deliberately supports a bounded local format set and is not a complete hosted libc implementation.

For the new explanatory example, entering Adi followed by Enter makes the line reader produce a terminated line, the scanner assign the token to the destination and the application format a greeting. This example explains the mechanism; it is not new execution evidence. The actual existing testbench and captured session use Ada, and both retain that spelling. The completion marker 0x48454c4f tells the observer that the successful application branch executed. Exact visible text and input routing still need their own checks.

## 6.6 Compiled C and interpreted BASIC

The C/BASIC Snake comparison asks where the game rules live at runtime. In the native version, `snake_compare_c.c` is compiled and linked into target instructions. In the BASIC version, numbered source in `snake.bas` remains data that a C interpreter reads. The interpreter itself is compiled into RISC-V instructions. In both cases the hardware CPU executes RISC-V; it never fetches a BASIC statement as a new machine opcode. Figure 17 shows the distinction. [15], [16]

For `LET X = X + 1`, the interpreter locates the statement, parses the expression, reads its variable array, performs arithmetic through its compiled implementation and stores the new variable value. A BASIC line label identifies language-level control flow, while the hardware PC continues traversing interpreter instructions. Changing the BASIC text changes the data being interpreted without redesigning the CPU or recompiling the interpreter. This is the educational benefit, bought with parsing and dispatch work.

The comparison uses simple independent game rules: a 44-by-21 arena including walls, length four initially and a maximum body length of 96. Direction input rejects immediate reversal. Each move advances the head/body, detects wall or body collision and handles growth/food placement. The BASIC interpreter does not call the native game's step routine. Shared platform services permit comparison at the visible arena boundary while the two implementations retain their own rule logic. [15]

:::figure execution

The interpreter has 26 signed 32-bit variables, a bounded 256-element array, up to 256 ascending numbered lines and a bounded expression recursion depth. It supports arithmetic, comparisons, LET, IF/THEN, GOTO, REM, END, PRINT and application callbacks such as KEY, DRAW and WAIT. It has no allocator or built-in device addresses. PEEK/POKE meaning belongs to the application callback; in the BASIC computer they reach a bounded scratch area, not arbitrary MMIO. These limits make the interpreter small and inspectable rather than a general language environment.

Cooperative scheduling combines input, game/interpreter work and other services on one C stack. A game dispatch executes one native tick or up to sixteen BASIC statements; input work is also bounded. WAIT records a deadline and returns so other tasks can run. No preemptive scheduler, independent task stack or hard latency guarantee is implied. Statement costs vary, so “sixteen statements” is a bound on language work count, not a fixed number of CPU cycles. [15], [16]

## 6.7 Editing and storage on the running computer

The BASIC computer adds a shell, line editor and four RAM file slots. The editor and a saved file are separate copies. SAVE copies the editor into a slot; OPEN copies a slot into the editor; RUN executes the editor text. Unsaved-change guards prevent accidental replacement unless an explicit discard form is used. Source capacity is 4,095 bytes plus termination within a 4,096-byte buffer, with at most 256 lines. A fifth filename is rejected rather than allocated from an unbounded heap. [16]

SAVE means RAM persistence within the session. Reset, power loss or loading new firmware can erase the programs. It is not a disk, flash filesystem or durable storage guarantee. This distinction is visible to users because editing and saving can succeed even though nothing survives a later reset. The design is still a useful self-contained authoring environment: the keyboard, display, interpreter and saved copies all operate on the FPGA computer once suitable firmware is running.

:::figure applications

Figure 18 includes real application evidence as static panels. The BASIC recording shows a program printing text and 1, 2, 3, then an edited version running under the same firmware. The preserved Snake readback shows a paused score-one checkpoint. These are sequential UART reads of Text Memory, rendered from retained character data. Playback timestamps identify positions in a teaching-retimed recording, not the original wall-clock duration of each operation. The figure does not depend on interactive controls or video playback. [15], [24]

## 6.8 What the application comparison supports

The September 5 comparison record reports equal arena bytes at a selected paused checkpoint and host tests with 1,000,039 paired state/arena comparisons plus directed expected outcomes. It also reports one native move taking 322 active cycles and one BASIC move taking 148,884. At 25 MHz those samples correspond to 12.88 µs and approximately 5.96 ms. The ratio is about 462, but it is a sampled workload result, not a universal interpreter slowdown or a worst-case execution bound. Waiting and input/heartbeat work were excluded from those active-work measurements. [15]

The same record gives IMEM sizes of 7,408 bytes for native C and 10,340 for BASIC; static DMEM plus the reserved stack was 5,384 and 10,472 bytes respectively. A separate font image is not added into IMEM or DMEM. Both implementations fit the platform comfortably, so separate images clarify the experiment rather than proving that both could not coexist. Stack reservation is not peak stack use. No new measurements were produced for this report.

The practical result is that interpretation trades execution work and state for editable rules on the running machine. C remains appropriate for compact fast application logic; BASIC makes representation and runtime behavior visible to a student. The comparison succeeds educationally because both routes terminate in the same CPU, keyboard and display contracts. It does not require an invented claim that the FPGA executes source text directly or that one sample predicts all application performance.
