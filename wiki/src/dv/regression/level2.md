# Level 2 RV32I Conformance

Level 2 is the cumulative RV32I policy-confidence suite. It includes Level 1
and adds the focused FENCE/FENCE.I and instruction/load/store alignment
programs. Its 3600-second planning budget equals the sum of all sixteen
expanded per-test timeouts; individual timeouts remain the enforced limits.

```text
python tools/build/frog_builder.py -regression -level level2
```

| Label | Purpose |
| --- | --- |
| all Level 1 labels | Inherited component, architecture, structured-DV, and SoC software evidence. |
| `cpu-rv32i-conformance-level2` | Execute legal fence no-ops, reserved MISC-MEM illegality, and exact instruction/load/store address-misalignment traps. |

The conformance action expands this level into the two policy programs and
checks a descriptor-owned signature plus exact trap count. A clean expanded
Level 2 run selects sixteen aggregate entries: fifteen execute and pass, while
the inherited `cpu-software-image-contract` reports `validated` and is excluded
from executed/passed totals.

Real execution needs ModelSim/Questa and a RISC-V compiler on a registered
self-hosted runner. Hosted CI validates the suite schema, builder registry,
level expansion, and dry-run commands without claiming simulation evidence.
Issue #39 owns the later decision to make Level 2 a required merge gate; Issue
#134 configures and validates the level but does not change that CI policy.

Executed runs write `workdir/regression/level2/summary.json`, `summary.md`, and
one normalized log per selected entry. Generated selector manifests, software
images, simulator work libraries, and logs remain ignored `workdir/` artifacts.
