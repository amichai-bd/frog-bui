# bin

Ownership: Repo-local wrapper scripts and host-tool entrypoints.

- `frog-build` / `frog-build.cmd` - repo-local Python builder wrapper. It
  invokes `tools/build/frog_builder.py` and currently implements hosted-safe
  bootstrap, host-check, config-QA, and target-list actions. Contract:
  `wiki/devops/python-builder.md`.

Further wrappers are filled by later workshop issues. See
`wiki/project/root-layout.md`.
