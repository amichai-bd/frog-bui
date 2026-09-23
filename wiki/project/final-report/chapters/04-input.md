# 4 Serial communication, keyboard and board input

## 4.1 UART as a controlled host interface

FROG uses one physical UART pair for live host control and application input. UART is asynchronous in the communication sense: the receiver is not given a separate bit clock. Both endpoints use an agreed rate and frame format. The DE10-Lite top selects 25 platform clocks per bit, giving exactly 1 Mbaud from the source-defined 25 MHz clock. The reusable receiver's default parameter of 217 clocks per bit is not the board configuration. Confusing those values would produce a wrong baud claim. [7], [17]

The frame format is 8-N-1: a low start bit, eight data bits sent least significant first, no parity bit, and a high stop bit. Figure 6 separates this byte-level framing from the larger 16-byte FROG packet. “One byte received” is an intermediate event; it is not yet permission to write memory or deliver a key to software.

:::figure uart_frame

The receiver first synchronizes the asynchronous pin through two flops. In its idle state it looks for a low level, checks the start bit near its middle, then samples each data bit at one-bit intervals. An internal eight-bit register named `data_shift` is updated at the selected bit index. Despite its name, the source implements indexed bit placement; the report does not assume an external shift-register component. After the stop-bit check, byte-valid and frame-error pulses tell the packet receiver what arrived. Reset abandons an incomplete byte. [7]

Transmit performs the inverse serialization. It accepts a parallel byte when idle, drives the start interval, emits its eight bits and returns the line high for stop/idle. The packet transmitter must respect byte readiness and the controller's response sequencing. Full-duplex wiring alone does not imply that arbitrary overlapping commands are supported. The host protocol uses explicit acknowledgments, response validation and bounded transfers.

## 4.2 Packet checking, routing and CRC

A request begins with 0xa5, version 1, an opcode and a sequence byte. Four-byte address and data fields follow, then byte-enable and burst-count fields. The final two bytes contain a 16-bit cyclic redundancy check (CRC), low byte first. Response framing uses 0x5a and a status field. The packet parser collects fields, validates framing/version/format and computes a running CRC over bytes 0 through 13. A truncated packet times out instead of waiting indefinitely. [7]

The CRC calculation starts at 0xffff, uses polynomial 0x1021, does not reflect input or output and has final XOR zero. The transmitter calculates the check value from its packet bytes and sends it. The receiver independently recalculates a value from the bytes it actually receives, then compares that value with the received CRC. It does not possess an untouched original packet to compare byte for byte. Figure 7 shows both this check and the subsequent command split.

:::figure uart_route

The check is error detection, not correction, authentication or a guarantee of delivery. Different messages can have the same 16-bit CRC. Some corruptions may therefore pass, and a deliberate sender can calculate a valid CRC for a malicious message. Format checks and sequence matching address additional failure modes but do not turn the link into a cryptographically protected channel. The report makes no measured bit-error rate or universal undetected-error probability claim. What the source establishes is the implemented calculation and rejection behavior.

Only a validated APPLICATION_INPUT request enters the 16-byte application FIFO. Its enabled low data lanes carry one to four bytes in order. If the complete payload does not fit, it is rejected atomically and a busy response is returned; accepting a prefix would corrupt multi-byte key sequences. Control and memory requests instead go to `rv_uart_host_ctrl`, which coordinates host accesses and explicit halt, reset-PC and resume actions. Unknown or malformed commands have no legitimate memory/input side-effect route. [7]

A host read returns a memory or register value; a host write modifies its selected address; a key request carries input bytes. These are different operations even though their bytes use the same wires. Most UART bytes are packet framing, fields or checks, and are never deposited as application text in DMEM. Target software determines whether accepted input bytes mean Set-2 events or another application encoding. SW9 remains an ordinary slide-switch input and does not select a UART mode.

Burst count is measured in 32-bit word beats, not bytes. The supported maximum is 16 words. Burst reads return successive words; burst-write and load-image sequences acknowledge individual beats with ascending addresses. The host checks status, sequence and expected response fields before proceeding. Readback can expose problems that an acknowledged write alone would miss, but a correct reply still proves only the transaction and address observed, not every behavior of the target program.

## 4.3 PS/2 electrical connection

PS/2 is a different physical protocol. The keyboard supplies clock and data; FROG receives them but does not send keyboard commands, drive keyboard LEDs or inhibit the clock. Figure 8 redraws the maintained resistor-only wiring contract. Keyboard VCC and both signal pull-ups use 3.3 V, with common ground. Clock reaches JP1 physical pin 1, GPIO[0], package V10; Data reaches JP1 physical pin 2, GPIO[1], W10. JP1 pins 29 and 30 supply the stated 3.3 V and ground connections. Header positions, GPIO indexes and FPGA package names are different identifiers. [9], [27]

:::figure ps2_circuit

The guide specifies one 4.7 kΩ pull-up on each signal. Each resistor joins a signal node to 3.3 V; neither is in series with the signal or connected as a pull-down. A released open-drain-style line returns high through the pull-up; a device pulling low sinks current. The nominal contribution from one 4.7 kΩ resistor at 3.3 V is approximately 0.70 mA, calculated as V/R. Additional existing pull-ups affect the total. This is a source-based circuit calculation, not a measured waveform.

A pull-up resistor does not convert 5 V signaling to 3.3 V. The documented circuit requires a keyboard that both supports PS/2 and operates with the 3.3 V supply. A passive USB-to-PS/2 adapter changes connections only when the keyboard already supports the alternate protocol; it cannot make a USB-only keyboard speak PS/2. A photograph cannot establish those properties. If 3.3 V operation fails, changing only the supply to 5 V would invalidate the interface contract. A separately characterized level-conversion solution would be a different design. [9]

The historical issue #269 describes approximately 5.1 kΩ pull-ups in the unchanged user setup. That record and the maintained 4.7 kΩ guide are not silently combined into one measured circuit. The schematic here represents the maintained guide; the issue's reported setup is identified separately. Neither the photographs nor the later functional report provides an instrument trace proving resistor values, transition times or worst-case electrical margins. The accepted scope is a compatible setup, not universal keyboard compatibility. [20]

## 4.4 From serial bits to buffered key events

The PS/2 receiver synchronizes Clock and Data into the platform domain and detects a falling clock edge using a retained previous sample. It recognizes a low start, collects eight data bits least significant first, samples odd parity and checks a high stop. The internal `shift_data` register receives each bit at its numbered position. Only after the frame is complete is a parallel scan-code event offered to the FIFO, with parity and frame-error flags. Serial-to-parallel reception therefore precedes queue storage. [8]

:::figure ps2_fifo

The eight-entry PS/2 FIFO preserves completed events until software reads them. `PS2_DATA` returns the oldest entry and pops it on an accepted valid read. Status reports valid, empty, full, count and sticky error information. A full queue drops the newest event and records overflow. Disabling receive abandons a partial frame but does not silently erase queued entries. Software can explicitly clear the FIFO and diagnostics. Figure 9 makes the separation between receiver state, completed-event storage and software interpretation visible.

PS/2 framing, Set-2 event encoding and ASCII are three layers. Framing tells the receiver how bits form a byte. Set-2 uses byte sequences to identify key press/release events: the A key has make code 0x1c, and its release uses 0xf0 followed by 0x1c. ASCII 0x41 means the character uppercase A. It is not the same code. Software remembers Shift, Caps Lock and prefixes before deciding whether a pressed key produces a character. Some events, including releases and navigation keys, produce no ASCII character at all. [8], [13]

Physical PS/2 and packet-UART input have separate queues. `keyboard_input.c` polls their source adapters and manages ownership of an incomplete prefix sequence so a release or extended prefix is not completed with an unrelated byte from another source. Both routes can feed the common software keyboard state, but UART injection bypasses the physical PS/2 pins and receiver. A successful injected greeting validates useful shared software, not keyboard wiring.

## 4.5 Joystick conversion and button filtering

The joystick introduces analog input. Its X and Y potentiometer wipers produce voltages, not software direction codes. They connect to Arduino A0/ADC_IN0 and A1/ADC_IN1, which this board's ADC configuration selects as ADC1 channels 1 and 2. A0 is not ADC channel zero in this configuration. The joystick is powered from 3.3 V even if its module label says +5V. A separate digital switch connects to Arduino D2/package AB7 with a 10 kΩ pull-up. Figure 10 combines a real project photograph with the source-derived paths. [10]

:::figure joystick

The MAX 10 analog-to-digital converter (ADC) converts the axes into unsigned 12-bit samples. FROG's wrapper derives a 10 MHz conversion clock from the 50 MHz reference using a dedicated PLL. Command and response traffic, channel alternation and retained X/Y samples use the 25 MHz platform domain. The sampler toggles channel selection only when a command is accepted and uses response channel tags to update the appropriate register. The source configures the ADC for 1 MSPS operation, but protocol/conversion overhead prevents treating that setting as a measured 500 ksample/s per axis. [10], [28]

MMIO registers 0x20000058 and 0x2000005c return the latest X/Y values in bits 11:0. Reads do not clear them, writes are ignored and the two axes update independently. The board's analog front end scales a nominal 5 V header range to the ADC range. A 3.3 V-powered stick consequently need not reach code 4095 or center at 2048. The software profile uses centers 1350 and 1360 and a 450-count dead zone. Outside that zone, the larger absolute displacement selects the direction, with X winning a tie. These are explicit software thresholds, not hidden interpretation in the ADC.

:::code src/sw/runtime/joystick.c|3|12|Current raw-sample-to-direction policy. The constants describe the accepted joystick profile [10].

The button follows a separate path: two synchronizer flops and a filter requiring 250,000 consecutive opposite samples at 25 MHz, approximately 10 ms plus synchronization. A bounce back clears qualification. `JOYSTICK_STATUS` bit zero then exposes an active-high pressed level. It is not an ADC sample, interrupt or event queue. Very short taps may be rejected by design. The September 7 record includes user-provided values of X=1348, Y=1363, button=0 near center, and X=2749, Y=1355, button=1 at a deflected position. Those observations are retained with their human attribution. [10]

## 4.6 Board I/O and checking boundaries

The platform also exposes ten LEDs, ten slide switches, two board keys and six eight-bit seven-segment outputs. Writable fields retain only their defined bits. The board top inverts active-low physical KEY pins before assigning the typed FPGA input record; `rv_mmio` then returns that record without another inversion. Thus a generic register-spec sentence about “no polarity conversion” must be read at its module boundary, not used to claim that board-level software sees raw active-low pins. [6], [17]

Peripheral checking spans several levels. UART component tests exercise frames, packet fields, invalid input, routing and responses. PS/2 tests exercise frame errors, buffering, accepted-access side effects and the activity diagnostic. Joystick tests can validate digital response capture and debounce counts without simulating the analog primitive. Physical voltages, actual keyboard compatibility and stick motion need separate board evidence. The bounded FIFO and polling design is explainable, but sustained input beyond service capacity remains a real limitation, not a defect that CRC or a deeper software layer automatically solves.
