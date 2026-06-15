# Ordered Workshop Issue Template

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
