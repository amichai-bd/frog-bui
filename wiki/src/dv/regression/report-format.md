# Regression Diagnostic Report Format

Every executed Level 0 or Level 1 regression writes two stable summaries beside
its per-test logs:

```text
workdir/regression/<level>/summary.json
workdir/regression/<level>/summary.md
```

Dry-run validates and reports the same selected commands on stdout but writes
neither summaries nor logs. Generated reports remain ignored output; CI may
retain them as review or failure artifacts.

Human stdout begins with `RESULT`, level/label target, board-touch state,
selected artifact, next action, and the current summary path when generated.
An executed run prefers the repository-relative `summary.md` path for triage.
A dry-run prints `RESULT: PLANNED`, `DETAILS: NOT_APPLICABLE`, and selected /
executed / planned counts; it never renders selected plans as `PASS`. Fail-fast
labels that were not reached remain `NOT_RUN`, while contract-only validation
renders `NOT_RUN (contract validated)` and stays separate from executed pass
totals. Canonical `summary.json` and builder `-json` fields are unchanged.

## JSON Contract

`summary.json` uses schema `frog.regression_summary.v1` and contains:

| Field | Meaning |
| --- | --- |
| `level`, `label` | Expanded regression level and optional single-label selection. |
| `manifest`, `output_root` | Configuration source and generated report root. |
| `result`, `ok`, `dry_run` | Overall execution status without treating planned work as a pass. |
| `counts` | Selected, executed, validated, planned, passed, failed, and fail-fast-not-run totals. A contract-only validation is neither executed nor passed. |
| `not_run_labels` | Ordered labels skipped after the first failure. |
| `fail_fast` | Always `true`; the first failure ends execution. |
| `tests` | Ordered per-test command, selector, runner, timeout, markers, result, and log information. |
| `failure` | First-failure diagnostic object, or `null` for a passing run. |
| `summary_json`, `summary_markdown` | Stable paths to the generated reports. |

The failure object identifies the test and selector, software image when the
action consumes one, optional seed, manifest/config, exact command and readable
command text, per-test log, reason, preserved artifacts, extracted failure
lines, and the configuration-owned next debug surface.

No current Level 0 or Level 1 test configures a seed, so reports say that the seed is
not configured rather than inventing one. A future seeded test may add `seed`
to its manifest entry and the runner will publish it unchanged.

## Markdown Contract And Triage

`summary.md` begins with the overall result/counts and a scannable table of
attempted results, including separately identified contract-only validations,
and their log pointers. On failure it adds a dedicated diagnostics section with
the failing test, software image, seed/config, reason, command,
log, next debug surface, preserved artifacts, and extracted failure lines.

An agent should triage in this order:

1. Open `summary.md` and identify the first failing label and reason.
2. Follow its per-test log path; do not rerun blind.
3. Inspect the named next debug surface and any software-image artifact path.
4. Use `summary.json` for automated reporting or issue/PR evidence.
5. Rerun the single label with `-regression -level <level> -label <label>` only
   after the first diagnostic evidence has been reviewed.

The complete per-test log and generated software-image directory are preserved
under ignored `workdir/` paths. Hosted CI retains its dry-run contract JSON in
`regression-diagnostics-<run-id>` for 14 days. The same artifact path includes
summaries and logs whenever a workflow job executes the regression in that
workspace; future self-hosted jobs must preserve this upload contract.
