# Platform Regression

This directory owns platform regression-level policy and the checked-in manifest
contract. `level0.md` defines the fast architectural/component gate, `level1.md` defines
the broader level0-inclusive suite, and `manifest-format.md` defines the fields
consumed by `python tools/build/frog_builder.py -regression`.

Suite membership is implemented in `cfg/ci/dv_regressions.json`. Generated
logs stay below ignored `workdir/regression/` paths or are retained as CI
artifacts; they are not wiki source.
