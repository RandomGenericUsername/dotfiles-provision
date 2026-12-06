---
id: REQ-164
title: "Mirror itr v0.6.1 (mapping unset)"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-164/
branch: ticket/REQ-164-itr-v061
---

# Mirror itr v0.6.1

`itr v0.6.1` is released (adds `mapping unset`). Its `--version` still reports
`0.6.1 contract 0.2.0`, so the pinned invocation-contract token is unchanged.

## Requirement

1. Bump the composition fixture CLI pin `itr` from `v0.6.0` to `v0.6.1`; update
   the cli-tools role assertion.
2. Targeted cli-tools/verify tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.132`; tag `v0.1.132`.

## Acceptance

- [ ] itr fixture pin `v0.6.1`; contract token stays `0.2.0`.
- [ ] Targeted tests + gates green; `v0.1.132` tagged.
