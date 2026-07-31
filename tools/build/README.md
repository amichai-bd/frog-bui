# build

Ownership: Python builder project and CLI implementation.

Entrypoint:

```text
python tools/build/frog_builder.py -bootstrap -tag local
```

The repo wrappers in `cfg/bin/` invoke this entrypoint as `frog-build`. The
issue #6 bootstrap slice implements hosted-safe targets only:

- `-bootstrap` - run the minimal builder target.
- `-host_check` - route to `tools/ci_check/host_check.py`.
- `-config_qa` - validate builder-owned config seeds.
- `-list_targets` - list implemented and planned target families.
- `-rtl_compile` - run the bootstrap RTL package/macro/datapath source check.
- `-dv_compile` - validate the structured CPU testbench; add `-simulator` for ModelSim compilation.
- `-software_image -selector c-smoke` - validate the first software-image selector.
- `-software_image_sim -selector c-smoke` - validate the first DV/SW smoke selector.

Later issues extend this directory with simulation, software-image, regression,
FPGA, statistics, and wiki-generation behavior. See
`wiki/devops/python-builder.md`.
