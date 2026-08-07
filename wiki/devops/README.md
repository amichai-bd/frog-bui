# DevOps

## TLDR

This section defines how FROG work moves through Git, GitHub, CI, runners, and
builder-owned automation while preserving reviewable evidence.

Use it when creating branches and PRs, selecting hosted or self-hosted runners,
interpreting CI responsibilities, or working with the Python builder contract.

## What This Section Owns

DevOps documentation connects the issue lifecycle to repeatable validation and
handoff. It distinguishes portable hosted checks from flows that genuinely need
licensed tools, local infrastructure, or FPGA hardware.

| Document | Use It For |
| --- | --- |
| [GitHub BKM](BKM-gh.md) | Branch, worktree, PR, review, CI, artifact, merge, and closure policy. |
| [CI And Runner Contract](gh-ci-and-runner.md) | Hosted/self-hosted responsibilities, gating, workflow behavior, and runner requirements. |
| [Python Builder](python-builder.md) | Builder bootstrap, target taxonomy, command/report behavior, and host dependency checks. |

## How To Navigate

Read the GitHub BKM before starting issue work or changing workflow policy.
Consult the CI and runner contract when deciding where validation belongs. Use
the Python builder document for builder entrypoints and machine-readable
evidence. The detailed issue state model and templates are maintained in the
[Git Issues section](../issues/README.md).
