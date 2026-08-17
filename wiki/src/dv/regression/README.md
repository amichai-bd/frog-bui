# Regression Overview

This section owns platform regression policy and the checked-in manifest
contract. [Level 0 Fast Regression](level0.md) defines the fast
architectural/component gate, [Level 1 Platform Regression](level1.md) defines
the broader Level 0-inclusive suite, [Level 2 RV32I Conformance](level2.md)
adds the focused fence and alignment policy gate, and [Platform Regression Manifest
Format](manifest-format.md) defines the fields consumed by
`python tools/build/frog_builder.py -regression`.
`report-format.md` defines the stable executed-run JSON/Markdown summaries and
the failure-triage order.

Suite membership is implemented in `cfg/ci/dv_regressions.json`. Generated
logs and summaries stay below ignored `workdir/regression/` paths or are
retained as CI artifacts; they are not wiki source.
