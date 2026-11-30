---
id: REQ-082
title: "Update the token-path count test for the overlay paths and release 0.1.114"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-082/
branch: ticket/REQ-082-token-path-test
---

# Update the token-path count test

REQ-077 added the seven `surface.overlay.*` token paths (65 -> 72) but the
unit test still asserted 65, so `make gates` was red on main even though the
pin-only lane stayed green. The test now asserts 72 and names every overlay
path explicitly.

## Acceptance

- [x] the test asserts 72 and the seven overlay paths.
- [x] the targeted test passes; gates-pin clean.
- [x] Annotated tag `v0.1.114` created, `main` fast-forwarded/pushed.
