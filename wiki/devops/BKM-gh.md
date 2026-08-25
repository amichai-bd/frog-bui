# GitHub And DevOps Best Known Methodology

This page defines the Git, GitHub, CI, review, and handoff policy used by the FROG 50-issue clean rebuild.

Use this page when deciding how GitHub, CI, runners, builder checks, branches, or PR evidence should behave. Focus on which work belongs on hosted runners, which work needs self-hosted resources, and what proof reviewers need.


## Philosophy

Issues, branches, PRs, checks, reviews, and closure comments preserve project
memory. Every change must have bounded scope, concrete spec traceability, and
evidence that a reviewer can use to decide whether it is complete.

`wiki/issues/BKM-issues.md` owns the issue lifecycle and label taxonomy.
`wiki/issues/template.md` owns the required issue body order.

## Methodology Points

1. **DevOps preserves rebuild memory.** Issues, branches, PRs, CI checks, reviews,
   and closure comments are how future agents rediscover intent. Chat and local-only
   notes are not substitutes for version-controlled evidence.

2. **Every change traces to one focused issue.** Code, wiki/specs, tools, tests,
   workflows, and CI changes belong to a bounded issue. For issues labeled
   `ordered`, that issue must be the current slot from
   `wiki/issues/50-issue-outline.md`; do not create a parallel rebuild stream.

3. **Specs and BKMs are named before work starts.** Each issue lists existing,
   created, or modified `wiki/` paths, governing BKMs, required skills, and any
   valid no-change rationale. DevOps issues must name this BKM when workflow
   policy changes.

4. **Work happens in focused worktrees and branches.** Create one disposable
   worktree under repo-root `worktrees/` and one branch from current `main` per
   issue or approved one-off task. Normal agent work does not happen in the
   primary checkout and does not land directly on `main`.

5. **One issue, one PR.** A PR closes exactly the relevant issue unless an approved
   exception is documented in the PR body. Do not bundle unrelated issues to save
   review rounds.

6. **PRs use the repository template.** Fill `.github/pull_request_template.md`
   completely: `Closes #<issue>`, concrete `wiki/` paths, validation commands and
   results, artifact classification, risks, and handoff impacts.

7. **State labels make progress visible.** Move issues through Open → InProgress →
   InReview → Closed using exactly one `state:*` label at a time, per
   `wiki/issues/BKM-issues.md`. Open the PR when entering InReview.

8. **Hosted CI is the default.** GitHub-hosted runners should run checks that need
   no local license, hardware, or board access. Portable policy and bootstrap
   checks belong on hosted runners.

9. **Self-hosted runners are justified, not convenient.** Use `runner:self-hosted`
   only when a required check needs Quartus, Questa, FPGA programming, board
   access, or another licensed/local environment. Document the justification in the
   issue and PR.

10. **CI failures must be actionable.** A failing check should expose the broken
    command, policy, or file path and preserve useful logs or artifacts. Do not
    silence, skip, or locally treat a required failure as passing.

11. **Merge requires evidence, not optimism.** Required GitHub checks, applicable
    policy checks, and review approval must complete before merge. A green local
    command or PR authorship does not replace review approval.

12. **Generated output stays out of source control.** Commit only declared source
    artifacts. Ignored build outputs, simulator databases, Quartus databases, and
    SOF/MIF/report artifacts belong in ignored locations or CI artifacts, not in
    the PR diff unless policy explicitly allows them.

13. **Closure completes the handoff.** After merge, add the issue closure comment
    required by `wiki/issues/BKM-issues.md`: what went well, what was difficult,
    how it was resolved, and remaining gaps or next-issue impacts. Apply
    `state:closed` before starting the next ordered slot for issues labeled
    `ordered`.

14. **Reviewers decide completeness from evidence.** A DevOps change is reviewable
    when the issue body, PR body, checks, and specs together show bounded scope,
    validation results or a documented blocker, and alignment with this BKM.

15. **Reference this BKM explicitly in DevOps issues.** Name `wiki/devops/BKM-gh.md`
    in Required BKMs when changing branch discipline, PR evidence, CI policy,
    runner labels, merge/closure gates, or review expectations. Also name the
    concrete governed path being updated, such as `wiki/devops/gh-ci-and-runner.md`,
    `.github/workflows/ci.yml`, or `tools/ci_check/`. Do not restate the whole
    BKM in the issue body.

## Issue-Driven Work

| Rule | Expected Implementation |
| --- | --- |
| Exactly 50 ordered issues | Use the slots in `wiki/issues/50-issue-outline.md`; do not create a parallel rebuild stream. |
| Every change has an issue | Code, wiki/specs, tools, tests, and workflow changes trace to one focused issue. |
| Issues reference specs | Each issue names existing, created, or modified `wiki/` paths and any no-change rationale. |
| Governing context is explicit | Each issue names required BKMs and repo-local skills/rules before work starts. |
| Scope and validation are bounded | In-scope, out-of-scope, commands, expected results, artifacts, and handoff are self-contained. |
| State is visible | Use Open, InProgress, InReview, and Closed according to the issue BKM. |

Label-based state is the current implementation. Full GitHub Projects
automation is intentionally deferred; lack of a Project field does not block an
issue whose labels and body satisfy the policy.

## Worktree And Branch Discipline

| Rule | Expected Implementation |
| --- | --- |
| Focused worktree | Create one child worktree under `worktrees/` for the issue or one-off task. |
| Focused branch | Create one branch tied to that worktree and issue from current `main`. |
| Naming correlation | Use matching names such as `worktrees/issue-10-dv-sw-smoke/` and `codex/issue-10-dv-sw-smoke`. |
| No normal work in the primary checkout | Make issue changes in the focused worktree, not in the primary checkout. |
| No normal work on `main` | Make issue changes on the focused branch. |
| Preserve unrelated work | Do not revert user or generated changes outside the issue scope. |
| One issue, one PR | A PR closes exactly its relevant issue unless an approved exception is documented. |
| Disposable cleanup | After PR merge and required closure evidence, remove the worktree and delete/prune the correlated branch when safe. |

## Pull Request Contract

Use `.github/pull_request_template.md`. A PR is ready for review only when it:

- Includes `Closes #<issue>` for exactly the relevant issue, unless an approved
  exception is explained.
- Names concrete governing and modified `wiki/` paths.
- Summarizes the implementation and intentional deferrals.
- Lists validation commands and their results.
- Identifies committed source artifacts, ignored generated output, and retained
  CI artifacts.
- Records known risks, blockers, assumptions, and next-issue impacts.
- Has no unrelated changes or generated output prohibited by repository policy.

The issue moves to InReview when the PR opens. Merge requires all repository
required checks, applicable policy checks, and required review approval. A PR
author must not treat authorship or a green local command as review approval.

## CI And Runner Policy

GitHub-hosted runners are the default for checks that need no local license,
hardware, or board. Self-hosted runners are reserved for justified Quartus,
Questa, FPGA programming, board access, or other licensed/local flows.

| Runner Label | Meaning |
| --- | --- |
| `runner:none` | Documentation or policy work with no runtime-specific validation. |
| `runner:hosted` | Normal GitHub-hosted CI can run all required checks. |
| `runner:self-hosted` | At least one required check needs licensed tools, hardware, or board access. |

Checks must expose the failing command or policy and preserve useful logs or
artifacts. A blocked check must be reported with the exact command, environment,
and failure; it must not be silently treated as passing.

Bootstrap and host-dependency checks run on hosted CI by default and follow the
generic tool UX contract in `wiki/tools/BKM-tools.md`: a help flag, optional
`-json` output, `-dry_run` for expensive flows, stable exit codes, and
actionable error/remediation text. The host check classifies tools as
required-now (fails hosted CI when missing) or required-later (reported with
remediation only). Licensed-tool, board, or simulator presence is validated
where those flows run, on `runner:self-hosted`. The host-check command and
report contract live in `wiki/devops/python-builder.md`.

## Merge And Closure

After required checks and approval:

1. Merge according to repository policy while preserving useful history.
2. Confirm the PR linked and closed the intended issue.
3. Add the issue closure comment required by `wiki/issues/BKM-issues.md`.
4. If the issue added a command-driven user feature, use
   `.agents/skills/feature-test-comment/SKILL.md` to add its concise,
   copy-paste quick-test comment. Skip this for documentation-only and internal
   changes.
5. Record remaining gaps, blockers, assumptions, and next-issue impacts.
6. Apply `state:closed` and close the issue before starting the next ordered
   slot for issues labeled `ordered`.

The closure comment must state what went well, what was difficult, and how the
difficulty was resolved.

For issues labeled `ordered`, do not start implementation for the next ordered
issue until the current ordered issue's PR is merged, the closure comment is
present, and the linked issue is closed with `state:closed`, unless the issue
records the dependency blocker and the documented human-approved exception.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Untracked work outside issues | Loses context for future agents. |
| Direct `main` edits | Breaks review flow and isolation. |
| Stacked branches without an exception | Obscures issue ownership and creates retarget/recovery work. |
| Starting the next ordered issue before closure | Breaks ordered rebuild traceability. |
| PR without concrete spec references | Breaks spec-driven development. |
| PR that closes multiple unrelated issues | Hides scope and completion evidence. |
| CI only on self-hosted machines | Blocks normal GitHub review for portable checks. |
| Merge without required approval | Removes the independent review gate. |
| Closure without a handoff comment | Loses implementation lessons and next-issue context. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/devops/BKM-gh.md` | This file: Git, GitHub, CI, runner, PR, and closure policy. |
| `wiki/devops/gh-ci-and-runner.md` | Hosted and self-hosted CI/runner technical contract. |
| `wiki/devops/python-builder.md` | Python builder bootstrap home and host-check command/report contract. |
| `.github/pull_request_template.md` | Required PR evidence structure. |
| `.github/workflows/` | Hosted CI workflow definitions. |
| `cfg/ci/` | CI helper inputs and hosted-check configuration. |
| `tools/ci_check/` | Bootstrap and policy checks used by CI. |

Focused branches, one-issue PRs, hosted-runner defaults, and self-hosted
runner reservation for licensed or hardware flows are part of this BKM.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Issue discipline | Issue body follows `wiki/issues/template.md`; state, milestone, discipline, runner, and blocker labels match `wiki/issues/BKM-issues.md`. |
| BKM reference | Issue and PR name `wiki/devops/BKM-gh.md` when DevOps workflow policy is in scope, plus any concrete governed spec or workflow path changed. |
| Worktree and branch discipline | Work happened in one focused issue worktree under `worktrees/` and one correlated branch created from current `main`; no unrelated primary-checkout or direct `main` edits. |
| Scope discipline | PR diff matches issue in-scope/out-of-scope boundaries; unrelated files and drive-by refactors are absent. |
| PR linkage | PR includes the intended `Closes #<issue>` statement for exactly one issue unless an approved exception is documented. |
| PR template | `.github/pull_request_template.md` sections are filled: summary, spec paths, validation, artifacts, risks, and handoff. |
| Spec discipline | PR names concrete governing and modified `wiki/` paths; behavior changes update DevOps specs in the same PR or justify no change. |
| Validation | Issue validation commands and results are recorded, or the exact blocker, environment, and partial evidence are documented. |
| CI discipline | Hosted checks cover portable work by default; any self-hosted requirement uses `runner:self-hosted` with justification. |
| CI diagnosability | Failing checks point to the broken command or policy; logs or artifacts are preserved for review. |
| Artifact discipline | Committed source artifacts are declared; ignored generated outputs and prohibited binaries are not in the PR. |
| Review discipline | Required GitHub checks, policy checks, and review approval complete before merge. |
| Closure discipline | Issue closure comment records outcome, difficulty, resolution, and handoff; `state:closed` is applied after merge. |
| Ordering discipline | For issues labeled `ordered`, the prior ordered issue is closed, or the dependency exception is recorded, before the next slot starts. |
