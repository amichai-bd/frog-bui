# Tool Specification: CI Statistics

## Entrypoint

```text
python tools/build/frog_builder.py -stats_collection
```

Options:

- `-dry_run` or `--dry-run`: validate configured report entries without reading
  inputs or writing output.
- `-json` or `--json`: print the collection result as JSON.
- `-config <path>`: override `cfg/ci/stats_collection.json`.
- `-output <path>`: override the configured output root; it must remain below
  `workdir/`.

`tools/stats/ci_stats.py` is implementation, not a separate supported flow.

## Input Contract

`cfg/ci/stats_collection.json` uses `frog.ci_stats_config.v1`. Each entry names
its stable label, category, exact builder command, owning runner, whether it is
required, execution mode, JSON input, expected outputs, report/log paths, and
failure-triage note.
Input JSON must be an object with a boolean `ok` field. Regression reports may
also contain `tests`; pass, validated, fail, and planned counts are normalized.

`mode: dry-run-contract` means hosted CI validated selection and command shape
only. Its nested tests remain `planned`; ModelSim/Questa execution belongs on
the reported `self-hosted` runner.

## Output Contract

The collector writes:

- `workdir/reports/ci-stats/ci-stats.json`, schema `frog.ci_stats.v1`;
- `workdir/reports/ci-stats/ci-stats.md`, the reviewer summary.

Both contain overall status, report/test counts, per-report status, category,
mode, owning runner, command, source report, log paths, and failure triage.
Regression log paths include the stable
`workdir/regression/<level>/summary.json`, `summary.md`, and per-test logs, so
the statistics artifact directs reviewers to the detailed regression report
without duplicating its diagnostic schema.
Missing required input/output, a failed report, or a required skipped report
makes collection fail, but the failure summary is still written so
`if: always()` artifact upload can preserve it. Validated, planned, and skipped
nested tests have separate counters and cannot increment the executed pass
counter.

Hosted CI uploads `ci-stats-<run-id>` for 14 days. These generated files remain
ignored local/CI output and are not committed.

## Validation

```text
python -m unittest tools.stats.test_ci_stats -v
python tools/build/frog_builder.py -stats_collection -dry_run
python tools/build/frog_builder.py -stats_collection
```
