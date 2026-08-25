# Ordered Workshop Issue Template

Use this template for each of the exactly 50 issues listed in
`wiki/issues/50-issue-outline.md`. Replace all angle-bracket placeholders and
remove instructional text before publishing the issue.

Use this page when planning or executing issue-driven work. The main thing to notice is how it preserves traceability: scope, labels, validation, artifacts, review, and closure are treated as project evidence rather than chat-only memory.

Use this template for each of the exactly 50 issues listed in
`wiki/issues/50-issue-outline.md`. Replace all angle-bracket placeholders and
remove instructional text before publishing the issue.

## Tracking

- Order: `<NN>/50`
- Milestone: `<MS1-v0.1 | MS2-v0.5 | MS3-v0.8 | MS4-v0.9 | MS5-v1.0>`
- State: `Open`
- Dependencies: `<issue numbers or none>`
- Discipline labels: `<one or more discipline:* labels>`
- Runner need: `<runner:none | runner:hosted | runner:self-hosted>`
- Blocker: `<none or a concrete blocker>`

## Spec References And Spec Action

- Existing specs: `<concrete wiki/ paths or none>`
- Specs to create: `<concrete wiki/ paths or none>`
- Specs to modify: `<concrete wiki/ paths or none>`
- Spec no-change rationale: `<reason or N/A>`
- Required BKMs: `<concrete wiki/ BKM paths>`
- Required skills/rules: `<repo-local SKILL.md, AGENTS.md, or rule paths, or none>`
- Scaffold action: `<create | extend | replace-placeholder | none>`

## Required Change Or Feature

<Describe the bounded outcome and why this issue owns it.>

## Affected Areas

- `<repository path>`

## In Scope

- `<required work>`

## Out Of Scope

- `<explicitly deferred work>`

## Success Criteria And Tests

- [ ] `<observable acceptance criterion>`
- [ ] `<validation command>` produces `<expected result>`
- [ ] Specs and implementation are aligned, or the no-change rationale is valid.
- [ ] Required CI/policy checks pass.
- [ ] Required review approval is recorded before merge.

## Mandatory Workflow Checklist

- [ ] Align step completed: issue scope, dependencies, and out-of-scope work are confirmed.
- [ ] Prior ordered issue is closed, or a documented exception/blocker exists.
- [ ] Dedicated issue branch exists.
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
- [ ] Closure comment was added with outcome, difficulty, resolution, and handoff.
- [ ] Linked issue was closed and labeled `state:closed`.
- [ ] For issues labeled `ordered`, the next ordered issue was not started before the PR was merged, closure comment was present, and linked issue was closed with `state:closed`, unless a documented human-approved exception exists.

## Generated Artifacts

- Source artifacts to commit: `<paths or none>`
- Ignored local outputs: `<paths or none>`
- CI artifacts to retain: `<names or none>`

## Handoff

- Follow-up gaps: `<details or none>`
- Blockers: `<details or none>`
- Assumptions: `<details or none>`
- Next-issue impacts: `<details or none>`

## Closure Comment

Before closing, add a concise issue comment that states:

- What went well.
- What was difficult.
- How it was resolved.
- Any remaining handoff information.

If this issue adds a command-driven feature that a user can directly try, also
apply `.agents/skills/feature-test-comment/SKILL.md` after merge. Add a short
`Quick test` comment with essential setup, exact copy-paste commands, expected
visible results, and necessary exit or restoration steps. Skip it for
documentation-only, policy-only, CI-only, refactor, and internal-only issues.
