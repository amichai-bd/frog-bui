# FROG BASIC Runtime

The freestanding C interpreter executes numbered BASIC source on the FROG CPU.
It has no allocator, OS dependency, built-in game rules, or physical device
addresses. Applications supply callbacks for input, memory-like services and
output. The same code runs in host tests and in RISC-V firmware.

## API And Ownership

`src/sw/include/frog/basic.h` declares `basic_vm`, `basic_io`, `basic_load` and
`basic_run`. The caller provides a valid VM, a NUL-terminated source buffer,
and optional callbacks. Source remains alive and unchanged until execution
finishes or another load replaces it. The VM owns its fixed state; it borrows
source-line pointers. Null VM/source arguments are outside the API contract.

`basic_load` clears VM variables, array and execution state, installs callbacks,
and validates ascending unique numeric labels (0..65535), up to 256 lines.
It returns false for invalid or empty line tables. Statement syntax is checked
when executed, not all at load time. `basic_run(vm, budget)` executes at most
that many statements, stopping on error, END, end of source, WAIT or YIELD.
Zero budget executes no statement. `error_line` identifies a runtime failure;
errors are currently generic, without separate syntax/bounds error codes.

## Language

| Surface | Contract |
| --- | --- |
| Variables | A..Z signed 32-bit integers; case insensitive. |
| Array | `@(index)`, 256 signed 32-bit values; bounds checked. |
| Expressions | Decimal literals through 4294967295; parentheses, unary +/-, multiplication, addition/subtraction, signed comparisons `= <> < <= > >=`. |
| Arithmetic | Wraps at 32 bits on the supported RV32/GCC target; no division. |
| Flow | LET, IF expression THEN label, GOTO, REM, END. |
| Output | PRINT one string literal or expression, or bare PRINT; each callback represents one line. No string variables or escapes. |
| Scheduling | YIELD returns control; WAIT 0..60000 records milliseconds and yields. The application owns the clock/deadline. |
| Services | KEY(), PEEK(address), POKE address,value, DRAW x,y,glyph, STATUS score,phase. |

Expression recursion is limited to 24 atom levels. Jumps binary-search the
validated line table. Keywords require a token boundary. Assignment, output,
jump and termination effects occur after trailing syntax is validated.
KEY/PEEK callbacks execute during expression evaluation and are not rolled back
if later syntax is invalid. This is not a transactional evaluator or security
sandbox. Callback policies define permitted addresses and drawing bounds;
the interpreter itself never dereferences BASIC PEEK/POKE addresses.

Missing KEY returns zero. Missing PEEK or a rejected/missing POKE produces an
error. Missing DRAW/STATUS is a no-op; missing PRINT is an error. PRINT borrows
its pointer only for the duration of the callback; text need not be NUL-terminated.

## Cooperative Executive

`frog_cooperative_dispatch` invokes caller-owned tasks in array order and counts
their dispatches. Each callback must return. Applications combine a bounded
interpreter slice with keyboard polling and display work. This is neither a
preemptive RTOS nor a hard latency guarantee: statement/callback cost varies,
and source scanning is bounded by the caller's actual source length, not budget.
There are no interrupts, independent task stacks, priorities or memory protection.

Each RV32 VM occupies 3236 bytes, including 2048 bytes of line pointers/labels,
1024 array bytes, 104 variable bytes and 60 execution/callback bytes. Host pointer
width changes host sizeof; these values are target layout, not an ABI promise.
The application's linker owns placement and stack reservation. This PR does
not change RTL, startup, MMIO, the linker, or existing software selectors.

## Validation

```powershell
python tools/build/basic_runtime.py test
python tools/build/basic_runtime.py test --dry-run
```

Linux uses cc with ASan/UBSan; Windows explicitly delegates the same test to
the default WSL distribution. It requires cc and Python there. Tests cover
arithmetic, callbacks, PRINT, WAIT/resume, malformed statements, source/array
limits, all 256 jump targets, recursion depths, bounded cooperative dispatch,
and 100000 malformed sources. Outputs stay under ignored `workdir/basic/`.
Hosted CI runs this test; no FPGA or licensed simulator is needed for this
runtime-only acceptance. Host tests do not establish CPU RTL correctness or
target stack high-water usage. Target applications and their execution evidence
are added in subsequent issues #248 and #249.

Governing contracts: [software BKM](../BKM-sw.md),
[startup](startup.md), [linker](linker.md),
[platform libraries](platform-libraries.md).
