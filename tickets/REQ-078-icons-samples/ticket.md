---
id: REQ-078
title: "Update the verify icon samples to the schema_major 2 @surface artifacts and release 0.1.110"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-078/
branch: ticket/REQ-078-icons-samples
---

# Update the verify icon samples

The verify sample list still named the pre-v2 artifacts: retired `system-*`
rows and bare names for groups that now serve several surfaces. The live
render produces `<stem>@<surface>.svg` for multi-surface groups (battery,
volume, microphone, bluetooth, media-transport-panel, brightness, media-*),
so the done-criterion failed even though all 73 @surface artifacts exist.

## Acceptance

- [ ] `verify_icons_samples` names only artifacts the live render produces.
- [ ] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.110` clean.
- [ ] Annotated tag `v0.1.110` created, `main` fast-forwarded/pushed.
- [ ] The bootstrap re-run passes the rendered-icons verify.
