# Workshop Software Programs

Purpose: define software programs owned by the workshop.

## Programs

| Program | Contract |
| --- | --- |
| `c-smoke` | Minimal freestanding C program writes `frog_smoke_signature = 0x46524f47`; used to validate builder, DV, and SW wiring. |

Later programs should define their pass/fail convention explicitly: halt,
signature, MMIO, console output, or another checked mechanism.
