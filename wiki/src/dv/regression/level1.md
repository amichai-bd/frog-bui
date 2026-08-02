# CPU Level1 Regression

Level1 is the broader CPU review-confidence suite. It includes all level0 tests
and adds the implemented structured-testbench compile and software-image
integration contract. Its current suite budget is 420 seconds.

Run it with:

```text
python tools/build/frog_builder.py -regression -level level1
```

The expanded labels are:

| Label | Purpose |
| --- | --- |
| `cpu-rv32i-smoke` | Inherited real architectural level0 simulation. |
| `cpu-dv-compile` | Compile the structured CPU testbench with ModelSim. |
| `cpu-software-image-contract` | Validate the current `c-smoke` software-image/DV integration contract. |

Run level1 nightly, before milestone integration, or before merge when a CPU
change crosses RTL, DV, and software-image boundaries. It is scheduled,
pre-merge-on-request, or manual on a registered self-hosted simulator runner;
it is not a GitHub-hosted PR requirement.

The software-image entry remains the currently implemented builder contract
check; it does not claim a second RTL simulation. Future issues may add tests
by extending the manifest without changing existing label meanings.

