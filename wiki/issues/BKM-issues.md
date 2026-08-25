# Issue Best Known Methodology

This page defines how the 50 ordered GitHub issues drive the FROG clean rebuild from planning through reviewed closure.

Use this page when planning or executing issue-driven work. Focus on how it preserves traceability: scope, labels, validation, artifacts, review, and closure are treated as project evidence rather than chat-only memory.


## Backlog Contract

`wiki/issues/50-issue-outline.md` is the bootstrap sequence and must contain
exactly 50 numbered issue slots. GitHub issue bodies are the source of truth for
the active scope, acceptance criteria, labels, and status of each slot.

Work proceeds in numeric order. A later issue may start only after the preceding
issue is closed, unless the later issue records the dependency blocker and the
reason for the exception. Do not create a parallel or expanded workshop backlog
to bypass this sequence.

## Issue State Flow

| State | GitHub Evidence | Entry Condition | Exit Condition |
| --- | --- | --- | --- |
| Open | Issue is open and has `state:open`. | Issue body is complete and dependencies are satisfied or named. | A focused branch exists and active work starts. |
| InProgress | Issue is open and has `state:in-progress`. | Governing specs, BKMs, and required skills have been read. | Validation is complete enough to open a PR, or a blocker is recorded. |
| InReview | Issue is open and has `state:in-review`. | A focused PR links the issue and required evidence. | Required CI/policy checks and approval are complete. |
| Closed | Issue is closed and has `state:closed`. | The PR is merged and the closure comment is present. | Final state. |

Only one `state:*` label may be present. Native GitHub open/closed state remains
authoritative if it conflicts with a label. Projects-field automation is
deferred; labels plus the self-contained issue body are the current contract.

## Label Taxonomy

| Dimension | Expected Labels | Rule |
| --- | --- | --- |
| Workshop | `workshop`, `ordered` | Apply both to all 50 rebuild issues. |
| State | `state:open`, `state:in-progress`, `state:in-review`, `state:closed` | Apply exactly one and update it at each transition. |
| Milestone | `MS1-v0.1`, `MS2-v0.5`, `MS3-v0.8`, `MS4-v0.9`, `MS5-v1.0` | Apply exactly one according to `50-issue-outline.md`. |
| Discipline | `discipline:project`, `discipline:devops`, `discipline:rtl`, `discipline:dv`, `discipline:sw`, `discipline:fpga`, `discipline:tools`, `discipline:wiki` | Apply every discipline materially changed by the issue. |
| Runner need | `runner:none`, `runner:hosted`, `runner:self-hosted` | Apply exactly one; use self-hosted only for licensed tools, hardware, or board access. |
| Blocker | `blocked` | Apply only while progress or review is blocked; explain the blocker in the issue. |

GitHub milestones may mirror the five milestone labels later. Until milestone
objects or Projects automation are introduced, the labels above are sufficient
and must stay aligned with the issue body.

Workshop, state, and milestone labels apply across the imported backlog.
Discipline and runner labels must be finalized no later than the transition to
InProgress, when the issue scope and required validation have been reviewed.

## Required Issue Body Order

Every issue uses `wiki/issues/template.md` and keeps these sections in order:

1. Tracking
2. Spec References And Spec Action
3. Required Change Or Feature
4. Affected Areas
5. In Scope
6. Out Of Scope
7. Success Criteria And Tests
8. Generated Artifacts
9. Handoff
10. Closure Comment

The spec section names existing specs, specs to create or modify, any no-change
rationale, governing BKM paths, and required repo-local skill or rule paths.
Validation commands must be concrete. If a command cannot run, record the exact
blocker and the evidence gathered instead.

## Canonical Issue Workflow

This file is the canonical source for ordered issue execution policy. `AGENTS.md`,
`README.md`, and repo-local skills should point here instead of duplicating the
full workflow. The issue and PR templates may carry enforcement copies of the
checklist below; when policy changes, update this BKM first and then update
those template copies in the same PR.

Every issue labeled `ordered` follows this mandatory sequence:

```text
Align -> Issue -> Worktree + Branch -> Code + Spec -> Test -> Commit -> Push ->
PR -> CI -> Code Review -> Merge -> Closure Comment -> Close Issue -> Next Issue
```

A focused issue worktree and branch are always required. Create normal Codex
task worktrees under repo-root `worktrees/`, with one child worktree assigned to
one issue or approved one-off task. Do not create parallel issue branches or
worktrees for normal ordered work.

The Align step means confirming the active issue scope, prior-issue/dependency
status, required BKMs and skills, branch needs, validation expectations, and any
conflict with current open issues, PRs, branches, or local changes before
implementation starts.

### Mandatory Issue Checklist

Copy this checklist into the issue or PR when an issue body does not already
contain equivalent evidence:

- [ ] Align step completed: issue scope, dependencies, and out-of-scope work are confirmed.
- [ ] Prior ordered issue is closed, or a documented exception/blocker exists.
- [ ] Dedicated issue worktree under `worktrees/` and correlated branch exist.
- [ ] `AGENTS.md`, referenced specs, governing BKMs, and required skills were read.
- [ ] Current open PRs/issues were checked for conflicts or mixed-scope work.
- [ ] Code changes are complete and limited to this issue.
- [ ] Spec/docs changes are complete, or a no-change rationale is recorded.
- [ ] Relevant tests/checks were run, or exact blockers are documented.
- [ ] Diff was reviewed for unrelated changes and generated outputs.
- [ ] PR was opened or updated with `Closes #<issue>` and concrete `wiki/` paths.
- [ ] CI passed, or failure/blocker is documented with evidence.
- [ ] Review comments were addressed.
- [ ] PR was merged only after required checks and review approval.
- [ ] Closure comment was added: what went well, what was difficult, how it was resolved, and handoff.
- [ ] Linked issue was closed and labeled `state:closed`.
- [ ] For issues labeled `ordered`, the next ordered issue was not started before the PR was merged, closure comment was present, and linked issue was closed with `state:closed`, unless a documented human-approved exception exists.

## Agent Workflow Per Issue

1. Read the issue body, every referenced `wiki/` file, governing BKM, and
   required skill completely.
2. Confirm the prior ordered issue is closed and set the current issue to
   InProgress.
3. Create one focused worktree under `worktrees/` and one correlated branch tied
   to the issue. Do not perform normal work in the primary checkout or on
   `main`.
4. Update specs and implementation together when behavior changes.
5. Run the issue validation commands and record relevant generated artifacts as
   source, ignored local output, or CI artifacts.
6. Open one focused PR that follows the PR policy and moves the issue to
   InReview.
7. After approval, passing required checks, and merge, add the closure comment,
   set the issue to Closed, and close it.

## PR And Closure Evidence

A PR must:

- Close exactly the relevant issue unless the PR explains an approved exception.
- Name concrete governing or modified `wiki/` paths.
- Summarize the bounded change and any intentional deferral.
- Include validation commands and results.
- Identify generated artifacts and confirm ignored outputs are not committed.
- Pass required CI and policy checks.
- Receive required review approval before merge.

Before closure, comment on the issue with concise answers to:

- What went well?
- What was difficult?
- How was it resolved?
- What follow-up gaps, blockers, assumptions, or next-issue impacts remain?

When the merged issue adds a command-driven feature that a user can directly
try, also use `.agents/skills/feature-test-comment/SKILL.md` to post a short
`Quick test` comment. It contains only essential setup, exact copy-paste
commands in execution order, expected visible behavior, necessary exit or mode
restoration, and one sentence explaining what the test proves. It does not
duplicate the PR validation table or implementation history. Skip this comment
for documentation-only, policy-only, CI-only, refactor, and internal-only work.

## Anti-Patterns

| Anti-Pattern | Why It Fails |
| --- | --- |
| Work without an ordered issue | Loses rebuild traceability. |
| Direct edits on `main` | Breaks review and isolation. |
| Parallel issue work without an exception | Mixes scope and makes review/closure ambiguous. |
| Starting the next ordered issue before merge and closure | Breaks the ordered rebuild contract. |
| Vague or implicit validation | Prevents a reviewer from deciding whether the issue is complete. |
| Labels as the only source of scope | Labels cannot replace a self-contained issue body. |
| Closing without the handoff comment | Future agents lose implementation context. |
| Inventing alternate directory names | Later issues cannot find the expected files. |

## Governed Paths

| Path | Role |
| --- | --- |
| `wiki/issues/50-issue-outline.md` | Exactly 50 ordered issue slots. |
| `wiki/issues/final-project-capabilities.md` | End-state capability contract. |
| `wiki/issues/template.md` | Required issue body structure. |
| `wiki/issues/BKM-issues.md` | This file: lifecycle, labels, workflow, and closure policy. |

Do not create `wiki/workshop/` in the clean-rebuild target. Workshop planning
belongs in GitHub issues and the `wiki/issues/` product files above.

## How Issues Should Reference This BKM

Name `wiki/issues/BKM-issues.md` when an issue changes lifecycle policy,
labels, template structure, closure evidence, or backlog discipline. Point to
the specific governed path being created or modified rather than restating the
whole workflow in the issue body.

## Review Checklist

| Check | Expected Evidence |
| --- | --- |
| Backlog | `50-issue-outline.md` still has exactly 50 ordered slots. |
| Body | All template sections are present in the required order. |
| Metadata | State, milestone, discipline, runner, and blocker metadata follow this policy. |
| Scope | In-scope and out-of-scope boundaries were honored. |
| Worktree and branch | One focused worktree under `worktrees/` and one correlated branch were used. |
| Ordering | For issues labeled `ordered`, no next ordered issue was started before merge, closure comment, and issue closure, unless an exception is documented. |
| Validation | Commands and results are recorded, or the exact blocker is documented. |
| Spec trace | Issue and PR name concrete `wiki/` and BKM paths. |
| Review | Required checks and approval completed before merge. |
| Closure | The final issue comment records outcome, difficulty, resolution, and handoff. |
