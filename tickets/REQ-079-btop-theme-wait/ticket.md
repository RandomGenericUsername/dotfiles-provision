---
id: REQ-079
title: "Wait for the runtime btop theme repoint before asserting it and release 0.1.111"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-079/
branch: ticket/REQ-079-btop-theme-wait
---

# Wait for the runtime btop theme repoint

The runtime repoints the consumer symlinks (btop themes included)
asynchronously after a generation commit; verify asserted the pointer
immediately and raced it — the old generation had been pruned, so the spine
symlink was momentarily broken even though the runtime was about to repoint it
(it resolved seconds later). Verify now waits up to 60 s for the selected
theme path to resolve before the stat/assert, so provisioning is deterministic
without duplicating the runtime's pointer ownership.

## Acceptance

- [x] verify waits for the theme path (60 s) before the stat/assert.
- [x] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.111` clean.
- [x] Annotated tag `v0.1.111` created, `main` fast-forwarded/pushed.
- [ ] The bootstrap re-run passes the btop theme verify.
