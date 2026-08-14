# ci

Ownership: CI helper inputs and hosted-check configuration.

The current hosted CI bootstrap calls:

```text
python tools/build/frog_builder.py -bootstrap -tag ci
```

Future files in this directory may select hosted-safe builder targets, but they
must remain checked-in source inputs. Generated logs and build outputs belong
under ignored `workdir/` locations or CI artifacts.

`dv_regressions.json` is the checked-in `frog.dv_regressions.v1` platform regression
manifest. It owns level purpose, ordered test labels, builder actions, runner
class, timeouts, and required log markers. Level1 includes level0 so broader
runs cannot accidentally omit the fast architectural gate. Generated logs are
written below the manifest-owned `reporting.output_root`, currently ignored
`workdir/regression/`.

`runtime_budget_seconds` and each test's `runner` are planning and CI-scheduling
metadata. The builder enforces only per-test `timeout_seconds`; it reports but
does not verify runner identity. Fail-fast is fixed Issue #18 behavior rather
than a configurable manifest field.

Each test also owns `failure_triage`, the likely next debug surface emitted on
failure. Executed runs preserve per-test logs and write stable
`summary.json`/`summary.md` files under `workdir/regression/<level>/` according
to `wiki/src/dv/regression/report-format.md`.

`stats_collection.json` is the Issue #20 `frog.ci_stats_config.v1` publication
contract. It maps builder JSON reports to stable compile/test/regression labels,
runner ownership, execution mode, report/log paths, and triage notes. The
builder writes normalized JSON and Markdown below `workdir/reports/ci-stats/`;
hosted CI retains them as `ci-stats-<run-id>` for 14 days.

## RTL Structure Report

Hosted CI runs `python -m unittest tools.ci_check.test_rtl_structure_check -v`
and records `frog.rtl_structure_report.v1` through
`frog_builder.py -rtl_compile -dry_run -json`. The report is an ignored CI input
for statistics/artifacts, not source. It covers synthesized RTL and FPGA wrapper
structure; self-hosted simulator and Quartus evidence retain their own rungs.
