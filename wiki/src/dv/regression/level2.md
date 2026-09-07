# Level 2 RV32I Conformance

Level 2 is the cumulative RV32I policy-confidence suite. It includes Level 1
and adds the focused FENCE/FENCE.I and instruction/load/store alignment
programs. Its 4680-second planning budget equals the sum of all nineteen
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
Level 2 run selects nineteen aggregate entries and all nineteen execute and pass.

Real execution needs ModelSim/Questa and a RISC-V compiler in a local or
self-hosted environment. Hosted CI validates the suite schema, builder
registry, level expansion, and dry-run commands without claiming simulation
evidence; every hosted dry-run entry remains `planned`. Real Level 2 execution
is manual, scheduled, or requested before merge while no simulator runner is
registered, and is not a required live merge gate. Runner registration and
measured reliable runtime are prerequisites before making it required. Issue
#134 configured and validated the level without changing this CI policy.

Executed runs write `workdir/regression/level2/summary.json`, `summary.md`, and
one normalized log per selected entry. Generated selector manifests, software
images, simulator work libraries, and logs remain ignored `workdir/` artifacts.
