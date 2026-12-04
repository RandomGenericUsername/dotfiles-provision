---
id: REQ-163
title: "Mirror ags-platform v1.9.2 (slot spot field)"
kind: requirement
status: in-progress
lane: 2 — bounded correction
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-163/
branch: ticket/REQ-163-platform-v192
---

# Mirror ags-platform v1.9.2

`ags-platform v1.9.2` is released (the slot `spot` field). The engine's static
platform mirror must move to `v1.9.2` or the composition pin will fail.

## Requirement

1. Bump `ags_platform_version` and `verify_ags_platform_version` to `v1.9.2`;
   update the platform role/verify fixtures, assertions and the fixture
   program-tuple.
2. Targeted platform/verify/pin-audit tests, `make gates-pin`,
   `make release-preflight TAG=v0.1.131`; tag `v0.1.131`.

## Acceptance

- [ ] Platform mirror `v1.9.2`; projection matches assets `v1.5.0`.
- [ ] Targeted tests + gates green; `v0.1.131` tagged.
