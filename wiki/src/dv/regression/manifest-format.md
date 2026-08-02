# CPU Regression Manifest Format

The checked-in CPU regression manifest is `cfg/ci/dv_regressions.json` with
schema `frog.dv_regressions.v1`. Regression policy belongs in this manifest,
not in individual tests.

Each level defines its purpose, runtime budget, CI policy, optional included
levels, and ordered tests. A test entry contains:

| Field | Contract |
| --- | --- |
| `label` | Stable `frog-build` test label, unique in the expanded level. |
| `selector` | Human-readable DV or software-image selector. |
| `builder_action` | Approved builder action invoked by the regression runner. |
| `args` | Ordered arguments passed to that action. |
| `runner` | Required runner class. CPU simulation uses `self-hosted`. |
| `timeout_seconds` | Per-test timeout enforced by the builder. |
| `required_log_markers` | Output strings required in addition to exit code zero. |

`-regression -level <level>` expands included levels first, executes tests in
manifest order, and stops at the first failure. Each executed test writes its
complete output to `workdir/regression/<level>/<label>.log`. These logs are
ignored generated output and may be uploaded by CI as review artifacts.

`-dry_run` validates and prints the expanded commands without running tests or
writing logs. `-json` reports the level, label, command, result, and log path.
An unknown level, label, action, malformed entry, timeout, nonzero command, or
missing required log marker fails with a nonzero exit status.

