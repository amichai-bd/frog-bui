# Platform Regression Manifest Format

The checked-in platform regression manifest is `cfg/ci/dv_regressions.json` with
schema `frog.dv_regressions.v1`. Regression policy belongs in this manifest,
not in individual tests.

Each level defines its purpose, runtime budget, CI policy, optional included
levels, and ordered tests. A test entry contains:

| Field | Contract |
| --- | --- |
| `label` | Stable regression test label, unique in the expanded level. |
| `selector` | Human-readable DV or software-image selector. |
| `builder_action` | Approved builder action invoked by the regression runner. |
| `args` | Ordered arguments passed to that action. |
| `runner` | CI-scheduling metadata reported by the builder; it does not verify runner identity. |
| `timeout_seconds` | Per-test timeout enforced by the builder. |
| `required_log_markers` | Output strings required in addition to exit code zero. |
| `failure_triage` | Configuration-owned next debug surface printed and stored when the test fails. |
| `seed` | Optional reproducibility seed; omitted by current deterministic tests. |

`runtime_budget_seconds` is an overall planning expectation; it is not an
aggregate runtime timeout. Only each test's `timeout_seconds` is enforced.
Levels 0, 1, and 2 are cumulative: Level 1 includes Level 0, and Level 2
includes Level 1. Their RV32I conformance entries invoke one builder action
whose suite descriptor expands into the focused programs assigned to the
requested conformance level; per-program selector manifests inherit only the
shared harness/source/link defaults declared by that suite.

`python tools/build/frog_builder.py -regression -level <level>` expands included
levels first, executes tests in manifest order, and always stops at the first
failure. Fail-fast is fixed behavior, not a configurable manifest setting.
Each executed test writes complete output below the consumed
`reporting.output_root` as `<level>/<label>.log`. The configured root must be a
repository-relative path under `workdir/`; it is currently
`workdir/regression`.

Every executed run also writes `summary.json` and `summary.md` below its level
directory according to `wiki/src/dv/regression/report-format.md`. The summary
preserves pass/fail counts, per-test log pointers, and a structured first-failure
diagnostic. Dry-run preserves its existing no-write behavior.

`-dry_run` and `-dry-run` validate and print expanded commands without running
tests or writing logs. `-json` emits the builder's structured result. Issue #20
normalizes that report through `cfg/ci/stats_collection.json`; dry-run tests
remain `planned` rather than executed passes. The Level 1 `c-smoke` action emits
`RESULT: contract-pass`; the regression runner normalizes that entry to
`validated`, excludes it from executed/passed totals, and preserves its log as
contract evidence. `-label` selects one exact stable
label after level inclusion is expanded.
An unknown level, label, action, malformed entry, timeout, nonzero command, or
missing required log marker fails with a nonzero exit status.
