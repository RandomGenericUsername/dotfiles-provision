---
id: REQ-165
title: "Mirror dotfiles-runtime v1.7.3"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-165/
branch: ticket/REQ-165-runtime-v173
---

# Mirror dotfiles-runtime v1.7.3

`dotfiles-runtime v1.7.3` is released (defaults merge + defaults hash; its
`version` output is `1.7.3`).

## Requirement

1. Bump the composition fixture `cli-tools.yaml` runtime pin to `v1.7.3`; update
   the cli-tools/verify assertions that pin it.
2. Targeted cli-tools/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.133`; tag `v0.1.133`.

## Acceptance

- [ ] Runtime fixture pin `v1.7.3`.
- [ ] Targeted tests + gates green; `v0.1.133` tagged.
