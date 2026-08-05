# Workshop Software Programs

## TLDR

This page is about Workshop Software Programs. This page define software programs owned by the workshop.

Use this page when specifying software that proves or uses the RTL. The main thing to notice is that target programs, runtime behavior, and generated images must be explicit enough for builder, DV, and FPGA flows to share.


Purpose: define software programs owned by the workshop.

## Programs

| Program | Contract |
| --- | --- |
| `c-smoke` | Freestanding platform-library program calls MMIO plus bounded VGA text/font, Set-2 keyboard, and callback-console self-checks. It writes `frog_smoke_signature = 0x46524f47` on zero errors or `0xbad00000 | error_count` on failure; builder plan validation precedes CPU/SoC execution in #28. |
| `rv32i-smoke` | Directed assembly smoke under `src/dv/rv_cpu/smoke/rv32i/` covering arith, branch, jump, and load/store categories. Pass/fail is the retire stream plus `RESULT: PASS` from `python tools/build/frog_builder.py -rv32i_smoke`. |

Later programs should define their pass/fail convention explicitly: halt,
signature, MMIO, console output, or another checked mechanism.
