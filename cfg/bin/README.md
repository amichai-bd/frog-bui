# bin

Ownership: Repo-local wrapper scripts and host-tool entrypoints.

- `frog-build` / `frog-build.cmd` - bootstrap builder wrapper. Currently
  implements only `-host_check`, routed to `tools/ci_check/host_check.py`.
  Later builder issues extend the remaining actions. Contract:
  `wiki/devops/python-builder.md`.

Further wrappers are filled by later workshop issues. See
`wiki/project/root-layout.md`.
