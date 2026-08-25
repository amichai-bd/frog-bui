---
name: feature-test-comment
description: >-
  Write and post a short GitHub issue comment showing exactly how a user can
  try a newly completed command-driven feature. Use during closeout only when
  the issue adds an observable user feature with real setup or commands; do not
  use for wiki-only, policy-only, refactor, CI-only, or internal-only changes.
---

# Feature Test Comment

## Qualify The Issue

Use this skill after the feature is merged when a user can directly try it by
running commands or following a short command-plus-hardware interaction.

Skip it when the issue only changes documentation, specifications, policy,
tests, CI, refactoring, internal architecture, or another result with no useful
end-user command sequence. Do not invent a command merely to make an issue
qualify.

## Write The Comment

Keep the comment short and practical:

1. Title it `Quick test for Issue #<number>`.
2. State only essential prerequisites such as a switch position, connected
   board, required service, or closed conflicting application.
3. Put exact copy-paste commands in one fenced block, in execution order. Use
   the user's shell and canonical repository path when known.
4. List the smallest interaction that demonstrates the feature, including the
   exact expected visible output.
5. Include exit, cleanup, or mode-restoration instructions only when needed.
6. End with one plain sentence explaining what the successful test proves.

Prefer fewer than 200 words. Do not paste implementation summaries, changed-file
lists, CI matrices, hashes, debugging history, or unrelated handoff details.
Keep important unresolved risks or follow-up blockers in the normal closure
handoff; add them here only when they affect the user's test.

## Verify And Post

- Verify every command against the merged `main` branch and actual acceptance
  evidence. Never guess paths, ports, selectors, expected output, or hardware
  state.
- Post only to the confirmed issue after merge. If a quick-test comment already
  exists, edit it instead of creating a duplicate.
- Use a Markdown body file with `gh issue comment --body-file` or
  `--edit-last --body-file`; do not pass escaped newlines that can render as
  literal `\n` text.
- This comment may accompany the concise closure handoff required by
  `wiki/issues/BKM-issues.md`; it does not replace material blocker or handoff
  evidence.

## Shape

~~~~markdown
## Quick test for Issue #<number>

1. <essential setup>
2. Run:

```powershell
<copy-paste command 1>
<copy-paste command 2>
```

3. <smallest interaction>
   - `<input>` → `<expected result>`

<Exit or restoration instruction, when needed.>

This proves <the user-visible capability>.
~~~~
