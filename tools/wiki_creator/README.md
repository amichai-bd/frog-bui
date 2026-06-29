# wiki_creator

Placeholder ownership: Wiki generation tool implementation.

Requirements and technical contract:

- `wiki/tools/wiki-creator/PRD.md` — user-facing requirements.
- `wiki/tools/wiki-creator/specs.md` — input tree, output/Pages contract,
  navigation roots, CLI behavior, and failure modes.

Wiki generation is a builder-owned action invoked through the Python builder /
repo-local wrappers, not a standalone human-entrypoint tool. Implementation is
filled by later workshop issues. See `wiki/project/root-layout.md` and
`wiki/tools/BKM-tools.md`.
