---
id: REQ-159
title: "Mirror itr v0.6.0 (opacity placeholder verb)"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-159/
branch: ticket/REQ-159-itr-v060
---

# Mirror itr v0.6.0

`itr v0.6.0` is released (opacity placeholder verb). Its `--version` still
reports `0.6.0 contract 0.2.0`, so the pinned `cli-invocation-contract` token is
unchanged.

## Requirement

1. Bump the composition fixture CLI pin `itr` from `v0.2.0` to `v0.6.0` (the
   engine reads `cli-tools.yaml` at run time; there is no in-role pin list).
2. Update the cli-tools role assertion that pins the itr fixture tag.
3. `make gates-pin`, the targeted cli-tools/verify modules, and
   `make release-preflight TAG=v0.1.127`.
4. Annotated `v0.1.127`; report `installer.pin: v0.1.127` and itr `v0.6.0`.

## Acceptance

- [ ] itr fixture pin `v0.6.0`; contract token stays `0.2.0`.
- [ ] Targeted tests + gates green.
- [ ] Annotated `v0.1.127`.
