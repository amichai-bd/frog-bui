# Workshop Software Programs

## TLDR

This page is about Workshop Software Programs. This page define software programs owned by the workshop.

Use this page when specifying software that proves or uses the RTL. The main thing to notice is that target programs, runtime behavior, and generated images must be explicit enough for builder, DV, and FPGA flows to share.


Purpose: define software programs owned by the workshop.

## Programs

| Program | Contract |
| --- | --- |
| `c-smoke` | Minimal freestanding C program writes `frog_smoke_signature = 0x46524f47`; used to validate builder, DV, and SW wiring. |
| `rv32i-smoke` | Directed assembly smoke under `src/dv/rv_cpu/smoke/rv32i/` covering arith, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |
| `fibonacci-cpu-smoke` | Freestanding C program that computes the one-based sequence `0, 1, 1, 2, 3, 5` at runtime. The real CPU must write fifth=`3`, sixth=`5`, then completion signature `0x4649424f` into the first three DMEM words. Run with `python tools/build/frog_builder.py -fibonacci_cpu_smoke`; UART and VGA are not part of the oracle. |

Later programs should define their pass/fail convention explicitly: halt,
signature, MMIO, console output, or another checked mechanism.
