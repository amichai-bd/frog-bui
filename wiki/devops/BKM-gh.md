# GitHub And DevOps Best Known Methodology

Purpose: define the Git, GitHub, CI, review, and handoff policy used by the FROG
50-issue clean rebuild.

## Philosophy

Issues, branches, PRs, checks, reviews, and closure comments preserve project
memory. Every change must have bounded scope, concrete spec traceability, and
evidence that a reviewer can use to decide whether it is complete.

`wiki/issues/BKM-issues.md` owns the issue lifecycle and label taxonomy.
`wiki/issues/template.md` owns the required issue body order.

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

## Branch Discipline

| Rule | Expected Implementation |
| --- | --- |
| Focused branch | Create one branch tied to the issue from current `main`. |
| No normal work on `main` | Make issue changes on the focused branch. |
| Preserve unrelated work | Do not revert user or generated changes outside the issue scope. |
| One issue, one PR | A PR closes exactly its relevant issue unless an approved exception is documented. |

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
4. Record remaining gaps, blockers, assumptions, and next-issue impacts.
5. Apply `state:closed` and close the issue before starting the next ordered slot.

The closure comment must state what went well, what was difficult, and how the
difficulty was resolved.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Untracked work outside issues | Loses context for future agents. |
| Direct `main` edits | Breaks review flow and isolation. |
| PR without concrete spec references | Breaks spec-driven development. |
| PR that closes multiple unrelated issues | Hides scope and completion evidence. |
| CI only on self-hosted machines | Blocks normal GitHub review for portable checks. |
| Merge without required approval | Removes the independent review gate. |
| Closure without a handoff comment | Loses implementation lessons and next-issue context. |

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Issue discipline | Body follows `wiki/issues/template.md` and metadata follows the issue BKM. |
| Branch discipline | Work happened on one focused issue branch. |
| PR linkage | PR includes the intended `Closes #<issue>` statement. |
| Spec discipline | PR names concrete governing and modified `wiki/` paths. |
| Validation | Commands, results, artifacts, and blockers are recorded. |
| CI discipline | Hosted checks are the default; self-hosted use is justified. |
| Review discipline | Required checks and approval complete before merge. |
| Closure discipline | Final issue comment and state transition complete the handoff. |
