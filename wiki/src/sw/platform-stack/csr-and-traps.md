## Machine Trap Runtime

Trap-aware programs include `frog/csr.h` and link
`src/sw/runtime/trap_entry.S` plus `src/sw/runtime/trap_runtime.c`. Startup writes
the direct address of `frog_trap_entry` to `mtvec` before calling `main`.

The assembly entry saves all caller-clobbered registers, reads `mcause`, `mepc`,
and `mtval`, calls `frog_trap_handler(cause, pc, value)`, restores the saved
registers, and executes `mret`. The default C handler is weak and skips the
faulting 32-bit instruction by writing `mepc = pc + 4`; an application may
replace it to log or apply a stricter policy.

The public header provides named CSR numbers, cause/inhibit constants, a trap
record, and inline CSR read/write/set/clear helpers. Such images declare
`"architecture": "rv32i_zicsr"`; the software-image builder passes the
manifest ISA and ABI to both compiler and linker. Existing `rv32i` image
manifests remain valid because startup uses the encoded `csrw mtvec,t0` word.

Executable example:

```text
python tools/build/frog_builder.py -software_image_sim -selector illegal-trap-runtime
```

On a Windows host where the RISC-V compiler is available only in WSL, build the
image there and use `-prebuilt` from Windows for ModelSim execution.
