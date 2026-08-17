# CPU Testbench Scoreboard

`rv_cpu_scoreboard` consumes the ordered committed-event mailbox and asks the
independent raw-instruction model for one expected record per event. It compares
every public `t_retire` field: PC, instruction, register write, memory effect,
CSR effect, trap flag, and trap cause.

## Diagnostics

Every field failure names category, independently decoded instruction kind,
commit index, field, expected value, and observed value. After any event
mismatch, one `FAIL-CONTEXT` line always prints the complete required context
together: commit index, expected/observed PC, expected/observed instruction,
expected/observed CSR address, expected/observed trap flag, and
expected/observed trap cause. This keeps an illegal-CSR, fence, or alignment
failure actionable without a waveform.

The non-failing intentional mismatch probe emits `EXPECTED-MISMATCH` before
DUT execution to demonstrate the base diagnostic format. Unsupported model
instructions, timeout, missing commits, missing load-use stall, retire during
reset, and retire during debug hold are failures.

## Focused Checks

Decoder-legality checks compare ADD/SUB/shift, forward-compatible FENCE/FENCE.I legality,
and all six CSR encodings directly against the DV-owned full-instruction enum.
They reject M-extension, reserved R-type/shift/JALR forms, and reserved
MISC-MEM fields. The wrong-path program contains a flushed illegal word. The
focused conformance scoreboards count exactly twenty-two illegal/reserved traps,
six reserved-MISC-MEM traps, and eleven instruction/load/store alignment
traps while comparing `mepc`/`mcause`/`mtval`, side-effect suppression, and
`mret` control flow.

## SoC Software Composition

`soc_software_scoreboard` extends completion policy without weakening the base
architectural comparison. Every supported committed instruction still checks
the independent PC/register/data-memory/VGA-memory/MMIO state. Volatile PS2
data/status reads adopt the retired public read value in the architectural
model; the serialized input stream, malformed-entry behavior, FIFO/control
state, and rendered result are independent harness oracles.

A declared DMEM signature write is necessary but not sufficient for pass. After
completion, selector checks cover the required public memory, MMIO, VGA, and
PS2 effects. The conformance harness additionally checks its descriptor-owned
signature and exact trap count and prints one `TRAP` record with selector,
retire/trap indices, PC, instruction, and cause for every committed exception.
Failures identify selector, image hash, time or commit index, oracle/field, and
expected/observed detail; regression reporting adds the log, generated-image
artifacts, command, and next debug surface.
