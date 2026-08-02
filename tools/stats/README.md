# CI statistics

`ci_stats.py` normalizes builder JSON results into reviewer-facing JSON and
Markdown reports. The public entrypoint remains builder-owned:

```text
python tools/build/frog_builder.py -stats_collection
```

Generated reports are written below ignored `workdir/reports/`; hosted CI
uploads them as `ci-stats-<run-id>` artifacts.
