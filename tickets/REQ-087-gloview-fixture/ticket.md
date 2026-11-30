---
id: REQ-087
title: "Add the GloView unit to the verify fixture and release 0.1.119"
kind: requirement
status: in-progress
lane: direct
links:
  openspec: none
  bmad: none
worktree: .worktrees/REQ-085/
branch: ticket/REQ-085-skin-fixture-overlay
---

# Add the GloView unit to the verify fixture

REQ-071 added the GloView activation contract to verify (unit + enabled wants
link + executable activator/rebuild helper), but the synthetic provisioned
layout never created them, leaving the autostart/verify tests red on main
(`File not found: .../dotfiles-gloview.service`).

## Acceptance

- [x] the fixture installs the unit, the wants link and both executable scripts.
- [x] the autostart/verify tests pass.
- [x] `make gates-pin` exits 0; `make release-preflight TAG=v0.1.119` clean.
- [x] Annotated tag `v0.1.119` created, `main` fast-forwarded/pushed.
