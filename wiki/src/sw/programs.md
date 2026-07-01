# Workshop Software Programs

## TLDR

This page is about Workshop Software Programs. This page define software programs owned by the workshop.

Use this page when specifying software that proves or uses the RTL. The main thing to notice is that target programs, runtime behavior, and generated images must be explicit enough for builder, DV, and FPGA flows to share.


Purpose: define software programs owned by the workshop.

## Programs

| Program | Contract |
| --- | --- |
| `c-smoke` | Minimal freestanding C program writes `frog_smoke_signature = 0x46524f47`; used to validate builder, DV, and SW wiring. |

Later programs should define their pass/fail convention explicitly: halt,
signature, MMIO, console output, or another checked mechanism.
